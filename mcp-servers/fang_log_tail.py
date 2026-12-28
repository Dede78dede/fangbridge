#!/usr/bin/env python3
"""FangBridge incremental log reader (Fase 33, stdlib only).

Replaces the orchestrator/auto-debug habit of re-reading every log
file from byte 0 on every call (33 MB of ``~/.deepseek/logs/*.log``
at Fase 33 analysis time).  Per-file state ``{inode, offset}`` is
persisted as JSON (atomic tmp+rename), so each call reads only the
bytes appended since the previous call: O(new), not O(total).

Rotation / truncation handling:
- inode changed (logrotate rename+recreate) -> restart from 0;
- size < saved offset (copytruncate) -> restart from 0;
- file disappeared -> its state entry is dropped;
- a trailing partial line (writer mid-write, no newline yet) is not
  consumed: the offset stays before it and it is read whole next time.

Semantics note: incremental reading returns *new* entries only.  The
first call (no state) reads the whole backlog once.  Callers that
need the full time window pass ``full=True`` to their wrapper and do
not advance the state.
"""

from __future__ import annotations

import glob
import json
import os
import time
from datetime import datetime


def parse_log_line(line: str, logfile: str, cutoff: float) -> dict | None:
    """Parse one log line exactly like the pre-Fase 33 reader did."""
    line = line.strip()
    if not line:
        return None
    try:
        entry = json.loads(line)
    except json.JSONDecodeError:
        if "ERROR" in line or "error" in line.lower():
            return {"file": logfile, "entry": line, "ts": time.time()}
        return None
    if not isinstance(entry, dict):
        return None
    ts = entry.get("ts", entry.get("timestamp", 0))
    if isinstance(ts, str):
        try:
            ts = time.mktime(datetime.fromisoformat(ts).timetuple())
        except ValueError:
            return None
    if isinstance(ts, (int, float)) and ts > cutoff:
        return {"file": logfile, "entry": entry, "ts": ts}
    return None


class IncrementalLogReader:
    """Offset/inode-persisted tail reader over a log directory."""

    def __init__(
        self,
        log_dir: str,
        state_path: str,
        patterns: tuple[str, ...] = ("*.log", "*.jsonl"),
    ) -> None:
        self.log_dir = log_dir
        self.state_path = state_path
        self.patterns = patterns
        self.bytes_read_last = 0

    # -- state ---------------------------------------------------------
    def _load_state(self) -> dict:
        try:
            with open(self.state_path) as f:
                state = json.load(f)
            return state if isinstance(state, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_state(self, state: dict) -> None:
        directory = os.path.dirname(self.state_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        tmp = f"{self.state_path}.tmp{os.getpid()}"
        with open(tmp, "w") as f:
            json.dump(state, f)
        os.replace(tmp, self.state_path)

    def _log_files(self) -> list[str]:
        files: list[str] = []
        for pattern in self.patterns:
            files.extend(glob.glob(os.path.join(self.log_dir, pattern)))
        return sorted(set(files))

    # -- reading -------------------------------------------------------
    def read_new(self, hours: int = 24, limit: int = 50) -> list[dict]:
        """Entries appended since the previous call, newest first.

        Advances and persists the offsets even for entries dropped by
        ``limit``/``hours`` filtering: they have been seen once, which
        is the point of incremental reading.
        """
        cutoff = time.time() - hours * 3600
        state = self._load_state()
        entries: list[dict] = []
        self.bytes_read_last = 0
        seen_paths = set()

        for logfile in self._log_files():
            seen_paths.add(logfile)
            try:
                st = os.stat(logfile)
            except OSError:
                continue
            saved = state.get(logfile) or {}
            offset = saved.get("offset", 0)
            if saved.get("inode") != st.st_ino or st.st_size < offset:
                offset = 0  # rotated or truncated: start over
            if st.st_size == offset:
                state[logfile] = {"inode": st.st_ino, "offset": offset}
                continue
            try:
                with open(logfile, "rb") as f:
                    f.seek(offset)
                    chunk = f.read()
            except OSError:
                continue
            self.bytes_read_last += len(chunk)
            # Do not consume a trailing partial line.
            last_newline = chunk.rfind(b"\n")
            if last_newline == -1:
                state[logfile] = {"inode": st.st_ino, "offset": offset}
                continue
            complete = chunk[: last_newline + 1]
            state[logfile] = {
                "inode": st.st_ino,
                "offset": offset + len(complete),
            }
            for raw in complete.splitlines():
                parsed = parse_log_line(
                    raw.decode(errors="ignore"), logfile, cutoff
                )
                if parsed is not None:
                    entries.append(parsed)

        # Drop state for files that no longer exist (rotated away).
        state = {p: s for p, s in state.items() if p in seen_paths}
        self._save_state(state)
        entries.sort(key=lambda e: e.get("ts", 0), reverse=True)
        return entries[:limit]

    def read_full(self, hours: int = 24, limit: int = 50) -> list[dict]:
        """Whole-window read (pre-Fase 33 behaviour), state untouched."""
        cutoff = time.time() - hours * 3600
        entries: list[dict] = []
        self.bytes_read_last = 0
        for logfile in self._log_files():
            try:
                if os.path.getsize(logfile) == 0:
                    continue
                with open(logfile, errors="ignore") as f:
                    for line in f:
                        self.bytes_read_last += len(line)
                        parsed = parse_log_line(line, logfile, cutoff)
                        if parsed is not None:
                            entries.append(parsed)
            except OSError:
                continue
        entries.sort(key=lambda e: e.get("ts", 0), reverse=True)
        return entries[:limit]
