"""FangBridge Session — Async context persistence.

Consolidates: fangbridge_session.py (save, load, list)
"""
import json
import os
import sqlite3
import time
import uuid
from typing import Any


class SessionStore:
    """Async session context with SQLite persistence."""

    def __init__(self, db_path: str = "~/.deepseek/data/sessions.db"):
        self.db_path = os.path.expanduser(db_path)
        parent = os.path.dirname(self.db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.execute("""CREATE TABLE IF NOT EXISTS sessions(
            id TEXT PRIMARY KEY, summary TEXT, context TEXT,
            created REAL, updated REAL, tags TEXT
        )""")
        self.conn.commit()

    async def save(self, summary: str, context: dict[str, Any] | None = None) -> str:
        """Save session context."""
        sid = f"ses_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        now = time.time()
        self.conn.execute(
            "INSERT OR REPLACE INTO sessions VALUES(?,?,?,?,?,?)",
            (sid, summary, json.dumps(context or {}), now, now, "[]")
        )
        self.conn.commit()
        return sid

    async def list_sessions(self, limit: int = 10) -> list[dict[str, Any]]:
        """List recent sessions."""
        rows = self.conn.execute(
            "SELECT id, summary, created FROM sessions ORDER BY created DESC LIMIT ?",
            (limit,)
        ).fetchall()
        return [{"id": r[0], "summary": r[1], "created": r[2]} for r in rows]

# Singleton
_session: SessionStore | None = None

def get_session() -> SessionStore:
    global _session
    if _session is None:
        _session = SessionStore()
    return _session
