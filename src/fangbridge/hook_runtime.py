"""vNext R6: shared hook/resource runtime (stdlib, fail-open friendly).

Hooks run on operator's interactive path on modest hardware: every helper is
bounded (bytes, rows, time), writes are atomic/private, SQLite reads never
create a DB, and resource snapshots read /proc without subprocesses.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import quote


def atomic_write_json(path: str | Path, data: Any, *, mode: int = 0o600) -> bool:
    """Unique-tmp + replace; concurrent hooks cannot tear each other's file."""
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        os.chmod(tmp, mode)
        os.replace(tmp, target)
        return True
    except OSError:
        return False


def tail_jsonl(path: str | Path, *, max_lines: int = 3,
               max_bytes: int = 262_144) -> list[dict[str, Any]]:
    """Last JSON objects reading at most ``max_bytes`` from the tail."""
    target = Path(path)
    try:
        size = target.stat().st_size
        with open(target, "rb") as fh:
            fh.seek(max(0, size - max(0, int(max_bytes))))
            raw = fh.read()
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for line in raw.decode(errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            parsed = json.loads(line)
        except ValueError:
            continue
        if isinstance(parsed, dict):
            out.append(parsed)
    return out[-max(0, int(max_lines)):] if max_lines else []


def sqlite_ro(path: str | Path, *, timeout: float = 2.0) -> sqlite3.Connection:
    """Read-only SQLite: never creates a missing DB, URI-escaped path."""
    uri = "file:" + quote(str(Path(path).expanduser())) + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=max(0.1, float(timeout)))
    conn.execute(f"PRAGMA busy_timeout={int(max(100, timeout * 1000))}")
    return conn


def rotate_if_large(path: str | Path, max_bytes: int) -> bool:
    """Rotate to ``<name>.1``.  (Path.with_suffix('.jsonl.1') raises
    ValueError, which silently disabled the old audit rotation.)"""
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.stat().st_size > int(max_bytes):
            os.replace(target, target.with_name(target.name + ".1"))
            return True
    except OSError:
        return False
    return False


def read_stdin_json(max_bytes: int = 1_048_576) -> dict[str, Any]:
    """Bounded hook payload read; non-object/invalid -> {} (fail-open)."""
    import sys
    try:
        raw = sys.stdin.buffer.read(max(0, int(max_bytes)) + 1)
        if len(raw) > max_bytes:
            return {}
        parsed = json.loads(raw.decode(errors="replace") or "{}")
    except (ValueError, OSError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def resource_snapshot() -> dict[str, Any]:
    """RAM/load from /proc, no subprocess, no resident monitor."""
    snap: dict[str, Any] = {"ts": time.time()}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith(("MemTotal:", "MemAvailable:", "SwapTotal:", "SwapFree:")):
                key, value = line.split(":", 1)
                snap[key.lower() + "_mb"] = int(value.split()[0]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    try:
        load1, load5, load15 = os.getloadavg()
        snap.update({"load1": round(load1, 2), "load5": round(load5, 2),
                     "load15": round(load15, 2)})
    except OSError:
        pass
    available = snap.get("memavailable_mb")
    snap["ram_low"] = bool(isinstance(available, int) and available < 300)
    return snap


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value)) if isinstance(value, str) else int(value)
    except (TypeError, ValueError):
        return default


def safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
