"""vNext R8: bounded soak runner (deadline, cancel, correct percentiles).

Default target is a local synthetic callable; calling a real MCP/LLM in a
soak is an explicit caller choice with its own budget/gate.  No unbounded
capture, no substring success, no sleep past the deadline.
"""
from __future__ import annotations

import statistics
import threading
import time
from collections.abc import Callable
from typing import Any


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = max(0.0, min(100.0, pct)) / 100.0 * (len(ordered) - 1)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    frac = rank - low
    return round(ordered[low] * (1 - frac) + ordered[high] * frac, 1)


def run_soak(call: Callable[[int], dict[str, Any]], *,
             duration_s: float = 60.0, interval_s: float = 60.0,
             max_iterations: int = 100,
             cancel_event: threading.Event | None = None,
             clock: Callable[[], float] = time.monotonic,
             sleep: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    duration_s = max(0.01, min(float(duration_s), 86400.0))
    interval_s = max(0.0, min(float(interval_s), 3600.0))
    max_iterations = max(1, min(int(max_iterations), 10000))
    start = clock()
    deadline = start + duration_s
    results: list[dict[str, Any]] = []
    iteration = 0
    while iteration < max_iterations:
        if cancel_event is not None and cancel_event.is_set():
            break
        if iteration > 0 and clock() >= deadline:
            break
        iteration += 1
        t0 = clock()
        try:
            outcome = call(iteration)
            success = bool(outcome.get("success", outcome.get("ok", False))) \
                if isinstance(outcome, dict) else False
            error = str(outcome.get("error", ""))[:120] \
                if isinstance(outcome, dict) else "non_dict_result"
        except Exception as exc:  # soak records, never crashes the runner
            success, error = False, type(exc).__name__
        results.append({"iteration": iteration, "success": success,
                        "error": error,
                        "latency_ms": round((clock() - t0) * 1000, 1)})
        remaining = deadline - clock()
        if iteration >= max_iterations or remaining <= 0:
            break
        sleep(min(interval_s, remaining))
    latencies = [float(r["latency_ms"]) for r in results if r["success"]]
    failures = sum(1 for r in results if not r["success"])
    return {
        "schema": "fangbridge.soak/1",
        "iterations": len(results), "failures": failures,
        "success_rate": round((len(results) - failures) / len(results) * 100, 1)
        if results else 0.0,
        "p50_ms": percentile(latencies, 50),
        "p95_ms": percentile(latencies, 95),
        "p99_ms": percentile(latencies, 99),
        "avg_ms": round(statistics.mean(latencies), 1) if latencies else None,
        "cancelled": bool(cancel_event is not None and cancel_event.is_set()),
        "results": results,
    }
