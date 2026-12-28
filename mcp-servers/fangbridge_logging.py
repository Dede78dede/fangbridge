# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Structured Logging — JSON logs with UUID tracing.
Stdlib-only. Log rotation. No external deps."""

import json
import os
import threading
import time
import uuid

# ═══ LOGURU — structured logging (drop-in) ═══
try:

    HAS_LOGURU = True
except Exception:
    HAS_LOGURU = False

LOG_DIR = os.path.expanduser("~/.deepseek/logs")
os.makedirs(LOG_DIR, exist_ok=True)

MAX_LOG_SIZE = 50 * 1024 * 1024  # 50 MB
MAX_LOG_FILES = 5

_log_lock = threading.Lock()
_request_uuid = None


# ── Logging Functions (used by MCP tools) ──
def log_info(msg: str) -> dict:
    """Write an INFO-level log entry."""
    uid = get_request_uuid()
    entry = {
        "level": "INFO",
        "ts": time.time(),
        "msg": msg,
        "uuid": uid,
        "trace_id": uid,
        "target": "fangbridge::core",
        "service": "fangbridge",
    }
    _write_log("fangbridge.log", entry)
    return {"status": "ok", "entry": entry}


def log_error(msg: str) -> dict:
    """Write an ERROR-level log entry."""
    uid = get_request_uuid()
    entry = {
        "level": "ERROR",
        "ts": time.time(),
        "msg": msg,
        "uuid": uid,
        "trace_id": uid,
        "target": "fangbridge::core",
        "service": "fangbridge",
    }
    _write_log("fangbridge.log", entry)
    return {"status": "ok", "entry": entry}


def log_get_recent(limit: int = 20) -> dict:
    """Get recent log entries."""
    log_file = os.path.join(LOG_DIR, "fangbridge.log")
    if not os.path.exists(log_file):
        return {"entries": [], "count": 0}
    with open(log_file) as f:
        lines = f.readlines()
    recent = []
    for line in lines[-limit:]:
        try:
            recent.append(json.loads(line.strip()))
        except json.JSONDecodeError:
            recent.append({"raw": line.strip()[:200]})
    return {"entries": recent, "count": len(recent)}


def _write_log(filename: str, entry: dict):
    """Write a JSON log line."""
    log_file = os.path.join(LOG_DIR, filename)
    _rotate_log(log_file)
    with _log_lock:
        with open(log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")


def set_request_uuid(uid=None):
    """Set UUID for current MCP request. Chain across server calls."""
    global _request_uuid
    _request_uuid = uid or str(uuid.uuid4())[:12]
    return _request_uuid


def get_request_uuid():
    """Get current request UUID."""
    global _request_uuid
    if not _request_uuid:
        _request_uuid = str(uuid.uuid4())[:12]
    return _request_uuid


def _rotate_log(log_file):
    """Rotate log file if too large."""
    if not os.path.exists(log_file):
        return
    size = os.path.getsize(log_file)
    if size > MAX_LOG_SIZE:
        for i in range(MAX_LOG_FILES - 1, 0, -1):
            old = f"{log_file}.{i}"
            new = f"{log_file}.{i + 1}"
            if os.path.exists(old):
                if os.path.exists(new):
                    os.remove(new)
                os.rename(old, new)
        os.rename(log_file, f"{log_file}.1")


def log(server_name, level, message, extra=None):
    """Write structured JSON log entry (OpenTelemetry-compatible)."""
    uid = get_request_uuid()
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "level": level,
        "uuid": uid,
        "trace_id": uid,  # OpenTelemetry standard
        "target": f"fangbridge::{server_name}",  # tracing target path
        "service": server_name,  # explicit service name
        "message": message,
    }
    if extra:
        entry["data"] = extra

    # Add RAM info for WARNING/ERROR
    if level in ("WARNING", "ERROR", "CRITICAL"):
        try:
            import subprocess

            r = subprocess.run(
                "free -m|grep Mem|awk '{print $7}'",
                shell=True,
                capture_output=True,
                text=True,
                timeout=2,
            )
            entry["ram_free_mb"] = int(r.stdout.strip())
        except Exception:
            pass

    log_file = os.path.join(LOG_DIR, f"{server_name}.log")

    with _log_lock:
        _rotate_log(log_file)
        with open(log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")


# Convenience functions
def info(server, msg, extra=None):
    log(server, "INFO", msg, extra)


def warn(server, msg, extra=None):
    log(server, "WARNING", msg, extra)


def error(server, msg, extra=None):
    log(server, "ERROR", msg, extra)


def stats(server_name=None):
    """Get logging statistics."""
    if server_name:
        log_file = os.path.join(LOG_DIR, f"{server_name}.log")
        if os.path.exists(log_file):
            return {
                "file": log_file,
                "size_mb": round(os.path.getsize(log_file) / 1024 / 1024, 2),
            }
        return {"file": log_file, "size_mb": 0}

    total = 0
    files = 0
    for f in os.listdir(LOG_DIR):
        if f.endswith(".log"):
            total += os.path.getsize(os.path.join(LOG_DIR, f))
            files += 1
    return {"total_logs": files, "total_size_mb": round(total / 1024 / 1024, 2)}


def handle(req):
    method = req.get("method", "")
    rid = req.get("id", 0)
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "log_info",
                        "description": "Write INFO log entry",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"msg": {"type": "string"}},
                            "required": ["msg"],
                        },
                    },
                    {
                        "name": "log_error",
                        "description": "Write ERROR log entry",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"msg": {"type": "string"}},
                            "required": ["msg"],
                        },
                    },
                    {
                        "name": "log_get_recent",
                        "description": "Get recent log entries",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"limit": {"type": "integer"}},
                        },
                    },
                ]
            },
        }
    if method == "tools/call":
        params = req.get("params", {})
        tool = params.get("name", "")
        args = params.get("arguments", {})
        if tool == "log_info":
            r = log_info(args.get("msg", ""))
        elif tool == "log_error":
            r = log_error(args.get("msg", ""))
        elif tool == "log_get_recent":
            r = log_get_recent(args.get("limit", 20))
        else:
            r = {"error": "unknown tool"}
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
        }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
