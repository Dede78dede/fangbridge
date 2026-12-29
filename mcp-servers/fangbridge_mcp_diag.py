#!/usr/bin/env python3
"""FangBridge MCP Diagnostics — log MCP/Hands/Engram call metadata.

Batch B hardening (Fase253): metadata only (server, method, tool,
latency, ok, truncated error) — request/response bodies are never
written. Import has no filesystem side effect; the log directory is
created lazily with mode 700 and daily files with mode 600. Caller
strings are control-char stripped and length-clamped, latency is
clamped, and malformed log lines are skipped with typed exceptions
(no bare except).
Usage: diag_log("server_name", request_json, response_json, latency_ms, error)
"""

import json
import os
import re
import time
from collections import deque
from typing import Any

LOG_DIR = os.path.expanduser("~/.deepseek/logs/diag")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
_MAX_LINES = 10000


def _clean(value: Any, maximum: int = 128) -> str:
    if not isinstance(value, str):
        return "-"
    return _CONTROL_RE.sub("", value)[:maximum] or "-"


def _logfile() -> str:
    return os.path.join(LOG_DIR, f"mcp_{time.strftime('%Y%m%d')}.jsonl")


def diag_log(server: str, request: dict[str, Any],
             response: dict[str, Any] | None = None,
             latency_ms: int = 0, error: str | None = None) -> None:
    """Log a single MCP call (metadata only, never bodies)."""
    if not isinstance(request, dict):
        request = {}
    params = request.get("params")
    tool = params.get("name", "-") if isinstance(params, dict) else "-"
    if isinstance(latency_ms, bool) or not isinstance(latency_ms, int):
        latency_ms = 0
    entry = {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "server": _clean(server),
        "method": _clean(request.get("method", "?")),
        "tool": _clean(tool),
        "latency_ms": max(0, min(latency_ms, 3600000)),
        "ok": isinstance(response, dict) and "result" in response,
        "error": _clean(error, 200) if error else None,
    }
    os.makedirs(LOG_DIR, mode=0o700, exist_ok=True)
    fd = os.open(_logfile(), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def diag_summary() -> dict[str, Any]:
    """Return summary of recent MCP activity (last _MAX_LINES entries)."""
    logfile = _logfile()
    if not os.path.exists(logfile):
        return {"status": "no_data", "calls": 0}
    calls: list[dict[str, Any]] = []
    with open(logfile, encoding="utf-8", errors="replace") as handle:
        for line in deque(handle, maxlen=_MAX_LINES):
            try:
                parsed = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                calls.append(parsed)
    ok = sum(1 for call in calls if call.get("ok"))
    fail = sum(1 for call in calls if not call.get("ok"))
    servers: dict[str, dict[str, int]] = {}
    for call in calls:
        name = _clean(call.get("server"))
        bucket = servers.setdefault(name, {"ok": 0, "fail": 0})
        bucket["ok" if call.get("ok") else "fail"] += 1
    return {
        "status": "ok" if fail == 0 else "degraded",
        "calls": len(calls),
        "ok": ok,
        "fail": fail,
        "servers": {name: counts for name, counts in servers.items()
                    if counts["fail"] > 0},
        "last_call": calls[-1] if calls else None,
    }


if __name__ == "__main__":
    print(json.dumps(diag_summary(), indent=2))
