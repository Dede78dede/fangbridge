"""FangBridge Structured Logging — Real-time with debug levels.

All modules log through this module. Logs are structured JSON,
rotated daily, with configurable verbosity via FB_LOG_LEVEL env var.
"""
from __future__ import annotations
import json, os, time, threading
from typing import Any, Optional

LOG_DIR = os.path.expanduser("~/.deepseek/logs")
os.makedirs(LOG_DIR, exist_ok=True)

LEVELS = {"DEBUG": 0, "INFO": 1, "WARNING": 2, "ERROR": 3}
_current_level = LEVELS.get(os.environ.get("FB_LOG_LEVEL", "INFO").upper(), 1)

_uuid: Optional[str] = None
_server: str = "fangbridge"
_lock = threading.Lock()

def set_level(level: str) -> None:
    global _current_level
    _current_level = LEVELS.get(level.upper(), 1)

def set_uuid(uid: str) -> None:
    global _uuid
    _uuid = uid

def get_uuid() -> Optional[str]:
    return _uuid

def init_logger(server_name: str) -> None:
    global _server
    _server = server_name

def _log(level: str, message: str, **extra: Any) -> None:
    if LEVELS.get(level, 9) > _current_level:
        return
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "level": level,
        "server": _server,
        "message": message,
    }
    if _uuid:
        entry["uuid"] = _uuid
    if extra:
        entry["data"] = extra  # type: ignore[str, Any, assignment]
    # RAM info for WARNING+
    if level in ("WARNING", "ERROR"):
        try:
            with open("/proc/meminfo") as mf:
                for line in mf:
                    if "MemAvailable" in line:
                        entry["ram_free_kb"] = int(line.split()[1])  # type: ignore[assignment]
                        break
        except Exception: pass
    
    log_file = os.path.join(LOG_DIR, f"{_server}.json.log")
    with _lock:
        with open(log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

def debug(message: str, **extra: Any) -> None:
    _log("DEBUG", message, **extra)

def info(message: str, **extra: Any) -> None:
    _log("INFO", message, **extra)

def warn(message: str, **extra: Any) -> None:
    _log("WARNING", message, **extra)

def error(message: str, **extra: Any) -> None:
    _log("ERROR", message, **extra)

def log_stats(server_name: Optional[str] = None) -> dict[str, Any]:
    """Return log statistics for a server."""
    name = server_name or _server
    log_file = os.path.join(LOG_DIR, f"{name}.json.log")
    if not os.path.exists(log_file):
        return {"server": name, "entries": 0}
    try:
        with open(log_file) as f:
            lines = f.readlines()
        levels: dict[str, int] = {}
        for line in lines:
            try:
                e = json.loads(line)
                lv = e.get("level", "?")
                levels[lv] = levels.get(lv, 0) + 1
            except Exception: pass
        return {"server": name, "entries": len(lines), "levels": levels}
    except Exception:
        return {"server": name, "entries": 0}
