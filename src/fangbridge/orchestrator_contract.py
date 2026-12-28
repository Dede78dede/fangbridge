"""vNext R3 residual: orchestrator contract, concurrency, cancellation, budget.

Pure stdlib, no I/O.  Naming is explicit: ``max_subtasks`` is a fan-out cap,
not recursion depth (the historical ``max_depth`` name is kept only as a
deprecated alias at the MCP boundary).  A timeout of an in-process handler
cannot kill its thread safely, so callers must report ``outcome_unknown``
rather than pretending cancellation happened.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Deadline:
    """Monotonic deadline plus cooperative cancellation flag."""

    timeout_s: float = 120.0
    _start: float = field(default_factory=time.monotonic, init=False)
    _cancelled: threading.Event = field(default_factory=threading.Event, init=False)

    def __post_init__(self) -> None:
        self.timeout_s = max(0.01, min(float(self.timeout_s), 3600.0))

    @property
    def deadline(self) -> float:
        return self._start + self.timeout_s

    def remaining(self) -> float:
        return max(0.0, self.deadline - time.monotonic())

    def expired(self) -> bool:
        return self.remaining() <= 0.0

    def cancel(self) -> None:
        self._cancelled.set()

    @property
    def cancelled(self) -> bool:
        return self._cancelled.is_set()

    def should_stop(self) -> bool:
        return self.cancelled or self.expired()

    def status(self) -> str:
        if self.cancelled:
            return "cancelled"
        if self.expired():
            return "deadline_exceeded"
        return "running"


@dataclass(frozen=True)
class RecursiveBudget:
    """Finite call budget for decompose -> execute -> synthesize.

    Total gateway calls are capped by ``max_calls``; synthesis retries may
    only spend calls left over after decomposition and execution.
    """

    max_subtasks: int = 2
    max_calls: int | None = None
    deadline_s: float = 120.0
    max_concurrent: int = 3

    def __post_init__(self) -> None:
        object.__setattr__(self, "max_subtasks", max(1, min(int(self.max_subtasks), 3)))
        object.__setattr__(self, "max_concurrent", max(1, min(int(self.max_concurrent), 3)))
        object.__setattr__(self, "deadline_s", max(0.01, min(float(self.deadline_s), 600.0)))
        default_calls = 1 + self.max_subtasks + 2
        calls = default_calls if self.max_calls is None else int(self.max_calls)
        # At least decompose+1 execute; never above decompose+3+3 synth.
        object.__setattr__(self, "max_calls", max(2, min(calls, 7)))

    @classmethod
    def from_legacy(
        cls,
        *,
        max_depth: int | None = None,
        max_subtasks: int | None = None,
        max_calls: int | None = None,
        deadline_s: float = 120.0,
    ) -> tuple[RecursiveBudget, list[str]]:
        warnings: list[str] = []
        if max_subtasks is None and max_depth is not None:
            max_subtasks = max_depth
            warnings.append("max_depth_deprecated_alias_for_max_subtasks")
        return (
            cls(
                max_subtasks=2 if max_subtasks is None else max_subtasks,
                max_calls=max_calls,
                deadline_s=deadline_s,
            ),
            warnings,
        )

    def synthesis_attempts(self, calls_used: int) -> int:
        assert self.max_calls is not None
        return max(0, min(3, self.max_calls - int(calls_used)))

    def as_dict(self, calls_used: int = 0) -> dict[str, Any]:
        return {
            "max_subtasks": self.max_subtasks,
            "max_calls": self.max_calls,
            "calls_used": int(calls_used),
            "deadline_s": self.deadline_s,
            "max_concurrent": self.max_concurrent,
        }


class ConcurrencyGate:
    """Bounded in-process concurrency; excess work is refused, not queued
    without bound (RAM/CPU on local-host are the scarce resource)."""

    def __init__(self, max_concurrent: int = 2) -> None:
        self.max_concurrent = max(1, min(int(max_concurrent), 4))
        self._sem = threading.BoundedSemaphore(self.max_concurrent)
        self._lock = threading.Lock()
        self._active = 0
        self._refused = 0

    def acquire(self, timeout_s: float = 0.0) -> bool:
        ok = self._sem.acquire(timeout=max(0.0, float(timeout_s)))
        with self._lock:
            if ok:
                self._active += 1
            else:
                self._refused += 1
        return ok

    def release(self) -> None:
        with self._lock:
            self._active = max(0, self._active - 1)
        self._sem.release()

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return {
                "max_concurrent": self.max_concurrent,
                "active": self._active,
                "refused": self._refused,
            }


def validate_orch_request(
    server: Any, tool: Any, args: Any, allowed_servers: Any
) -> dict[str, Any] | None:
    """Return an error dict, or None when the request shape is valid."""
    if not isinstance(server, str) or not server.strip():
        return {"error": "invalid_request", "detail": "server must be a non-empty string"}
    if not isinstance(tool, str) or not tool.strip():
        return {"error": "invalid_request", "detail": "tool must be a non-empty string"}
    if args is not None and not isinstance(args, dict):
        return {"error": "invalid_request", "detail": "args must be an object"}
    if server not in allowed_servers:
        return {
            "error": "unknown_orchestrator",
            "detail": f"Unknown orchestrator '{server}'",
            "available": sorted(str(s) for s in allowed_servers),
        }
    return None


def normalize_orch_response(resp: Any) -> dict[str, Any]:
    """Normalize a legacy MCP handle() response to one contract shape."""
    import json

    if not isinstance(resp, dict):
        return {"error": "protocol_error", "detail": "handler returned non-object"}
    if isinstance(resp.get("error"), dict):
        err = resp["error"]
        return {
            "error": "orchestrator_error",
            "code": err.get("code"),
            "detail": str(err.get("message", "unknown"))[:300],
        }
    result = resp.get("result")
    if not isinstance(result, dict):
        return {"error": "protocol_error", "detail": "missing result object"}
    content = result.get("content")
    if not isinstance(content, list) or not content:
        return {"error": "protocol_error", "detail": "missing result content"}
    first = content[0]
    if not isinstance(first, dict) or not isinstance(first.get("text"), str):
        return {"error": "protocol_error", "detail": "content[0].text must be string"}
    try:
        parsed = json.loads(first["text"])
    except ValueError:
        return {"text": first["text"]}
    return parsed if isinstance(parsed, dict) else {"value": parsed}
