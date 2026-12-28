"""FangBridge Enhanced Logging (v8.0.0) — request tracing, performance, errors.

Usage:
    from fangbridge.utils.log_enhanced import log_request, log_performance, log_exception
    log_request("gateway.call", "prompt...", 200, 45.2)
"""
from __future__ import annotations

import json
import os
import threading
import time
import traceback as _tb
from datetime import datetime

LOG_DIR = os.path.expanduser("~/.deepseek/logs")
os.makedirs(LOG_DIR, exist_ok=True)

MAX_LOG_SIZE = 50 * 1024 * 1024  # 50 MB
MAX_LOG_FILES = 5

_lock = threading.Lock()

# ── Helpers ──
def _rotate(filepath: str) -> None:
    if not os.path.exists(filepath): return
    if os.path.getsize(filepath) > MAX_LOG_SIZE:
        for i in range(MAX_LOG_FILES - 1, 0, -1):
            old = f"{filepath}.{i}"; new = f"{filepath}.{i+1}"
            if os.path.exists(old):
                if os.path.exists(new): os.remove(new)
                os.rename(old, new)
        os.rename(filepath, f"{filepath}.1")

def _write(filepath: str, entry: dict[str, object]) -> None:
    _rotate(filepath)
    with _lock:
        try:
            with open(filepath, "a") as f:
                f.write(json.dumps(entry, default=str) + "\n")
        except Exception:
            pass

def _read(filepath: str, limit: int = 20) -> list[dict[str, object]]:
    if not os.path.exists(filepath): return []
    with open(filepath) as f:
        lines = f.readlines()
    entries = []
    for line in lines[-limit:]:
        try: entries.append(json.loads(line.strip()))
        except json.JSONDecodeError: pass
    return entries

# ── Public API ──
def log_request(method: str, path: str, status: int, duration_ms: float, agent: str = "?") -> None:
    _write(os.path.join(LOG_DIR, "requests.jsonl"), {
        "ts": time.time(), "iso": datetime.now().isoformat(),
        "method": method, "path": path, "status": status,
        "duration_ms": round(duration_ms, 2), "agent": agent,
    })

def log_performance(operation: str, duration_ms: float, metadata: dict[str, object] | None = None) -> None:
    _write(os.path.join(LOG_DIR, "performance.jsonl"), {
        "ts": time.time(), "operation": operation,
        "duration_ms": round(duration_ms, 2), "metadata": metadata or {},
    })

def log_exception(exc: Exception, context: str = "") -> None:
    _write(os.path.join(LOG_DIR, "errors.jsonl"), {
        "ts": time.time(), "iso": datetime.now().isoformat(),
        "exception": type(exc).__name__, "message": str(exc)[:500],
        "context": context, "traceback": _tb.format_exc()[:2000],
    })

def log_metric(name: str, value: float, tags: dict[str, object] | None = None) -> None:
    _write(os.path.join(LOG_DIR, "metrics.jsonl"), {
        "ts": time.time(), "metric": name, "value": value, "tags": tags or {},
    })

def log_startup(version: str = "8.0.0") -> None:
    import platform

    import psutil
    entries = [
        f"FangBridge v{version} started",
        f"Python: {platform.python_version()}",
        f"Platform: {platform.platform()}",
        f"RAM: {psutil.virtual_memory().total // 1024**3} GB total",
        f"CPU: {psutil.cpu_count()} cores",
    ]
    for e in entries:
        _write(os.path.join(LOG_DIR, "startup.jsonl"), {"ts": time.time(), "msg": e})

def get_recent_errors(limit: int = 20) -> list[dict[str, object]]:
    return _read(os.path.join(LOG_DIR, "errors.jsonl"), limit)

def get_recent_requests(limit: int = 20) -> list[dict[str, object]]:
    return _read(os.path.join(LOG_DIR, "requests.jsonl"), limit)

def get_performance(limit: int = 50) -> list[dict[str, object]]:
    return _read(os.path.join(LOG_DIR, "performance.jsonl"), limit)
