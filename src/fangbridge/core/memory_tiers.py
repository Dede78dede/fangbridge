"""FangBridge Tiered Memory (TencentDB-inspired, L0-L3 pipeline with feedback loop).

4-tier progressive memory architecture:
  L0 — Raw conversation: full original text, immutable ground truth
  L1 — Atomic memory: extracted facts, preferences, constraints
  L2 — Scenario summary: aggregated memories per task context
  L3 — User profile: stable long-term traits distilled over time

Built on SQLite, zero external API dependencies.
Uses existing LLM Gateway for extraction/summarization.
"""
from __future__ import annotations
import os, time, json, hashlib, threading, asyncio
from typing import Any, Optional
from dataclasses import dataclass, field

DB_PATH = os.path.expanduser("~/.deepseek/data/tiered_memory.db")
L1_EXTRACT_INTERVAL = 5
L2_SUMMARIZE_INTERVAL = 20
L3_PROFILE_INTERVAL = 50
L1_EXTRACT_PROMPT = "Extract 1-3 atomic facts from: "
L2_SUMMARIZE_PROMPT = "Summarize: "
L3_PROFILE_PROMPT = "Distill user traits from: "


@dataclass
class MemoryEntry:
    id: str
    content: str
    confidence: float = 0.5
    access_count: int = 0
    last_accessed: float = field(default_factory=time.time)
    tags: list[str] = field(default_factory=list)


class TieredMemory:
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or DB_PATH
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self.conn = self._create_tables()
        self._l0_count = 0
        self._l2_count = 0
        self._lock = threading.Lock()

    def _create_tables(self):
        import sqlite3
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS l0_raw (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                created_at REAL DEFAULT (unixepoch())
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS l1_atomic (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                confidence REAL DEFAULT 0.5,
                access_count INTEGER DEFAULT 0,
                last_accessed REAL DEFAULT (unixepoch()),
                tags TEXT DEFAULT '[]',
                l0_source TEXT,
                FOREIGN KEY (l0_source) REFERENCES l0_raw(id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS l2_scenario (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                source_l1_ids TEXT DEFAULT '[]',
                created_at REAL DEFAULT (unixepoch())
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS l3_profile (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                confidence REAL DEFAULT 0.5,
                updated_at REAL DEFAULT (unixepoch())
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS causal_links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cause TEXT NOT NULL,
                effect TEXT NOT NULL,
                confidence REAL DEFAULT 0.5,
                created_at REAL DEFAULT (unixepoch())
            )
        """)
        conn.commit()
        return conn

    # ── L0: Raw Conversation ─────────────────────────────
    def store_l0(self, content: str) -> str:
        entry_id = hashlib.sha256(content.encode()).hexdigest()[:16]
        with self._lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO l0_raw (id, content) VALUES (?, ?)",
                (entry_id, content)
            )
            self.conn.commit()
        self._l0_count += 1
        return entry_id

    # ── L1: Atomic Memory ────────────────────────────────
    def extract_l1_from_l0(self, l0_id: str) -> list[str]:
        with self._lock:
            row = self.conn.execute("SELECT content FROM l0_raw WHERE id=?", (l0_id,)).fetchone()
            if not row:
                return []
            content = row[0]
        facts = self._llm_extract(L1_EXTRACT_PROMPT + content[:500])
        return [self.store_l1(f) for f in facts]

    def store_l1(self, content: str, l0_source: str | None = None) -> str:
        entry_id = hashlib.sha256(content.encode()).hexdigest()[:16]
        with self._lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO l1_atomic (id, content, l0_source) VALUES (?, ?, ?)",
                (entry_id, content, l0_source)
            )
            self.conn.commit()
        return entry_id

    def search_l1(self, query: str, top_k: int = 10) -> list[dict]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, content, confidence FROM l1_atomic WHERE content LIKE ? ORDER BY confidence DESC LIMIT ?",
                (f"%{query}%", top_k)
            ).fetchall()
        return [{"id": r[0], "content": r[1], "confidence": r[2]} for r in rows]

    # ── L2: Scenario Summary ─────────────────────────────
    def summarize_l1_to_l2(self, scenario: str) -> str | None:
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, content FROM l1_atomic ORDER BY last_accessed DESC LIMIT ?",
                (L2_SUMMARIZE_INTERVAL,)
            ).fetchall()
        if len(rows) < 3:
            return None
        ids = [r[0] for r in rows]
        combined = " ".join(r[1] for r in rows)
        summary = self._llm_extract(L2_SUMMARIZE_PROMPT + combined[:500])
        return self.store_l2(summary[0] if summary else combined[:200], ids)

    def store_l2(self, content: str, source_l1_ids: list[str]) -> str:
        entry_id = hashlib.sha256(content.encode()).hexdigest()[:16]
        with self._lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO l2_scenario (id, content, source_l1_ids) VALUES (?, ?, ?)",
                (entry_id, content, json.dumps(source_l1_ids))
            )
            self.conn.commit()
        self._l2_count += 1
        return entry_id

    # ── L3: User Profile ─────────────────────────────────
    def update_profile(self) -> list[dict]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT content FROM l2_scenario ORDER BY created_at DESC LIMIT ?",
                (L3_PROFILE_INTERVAL,)
            ).fetchall()
        if not rows:
            return []
        combined = " ".join(r[0] for r in rows)
        traits = self._llm_extract(L3_PROFILE_PROMPT + combined[:500])
        results = []
        for trait in traits:
            parts = trait.split(":", 1)
            key = parts[0].strip() if len(parts) > 1 else trait[:50]
            value = parts[1].strip() if len(parts) > 1 else trait
            with self._lock:
                self.conn.execute(
                    "INSERT OR REPLACE INTO l3_profile (key, value, confidence) VALUES (?, ?, 0.5)",
                    (key, value)
                )
            results.append({"key": key, "value": value})
        self.conn.commit()
        return results

    def get_profile(self) -> dict[str, dict]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT key, value, confidence FROM l3_profile ORDER BY confidence DESC"
            ).fetchall()
        return {r[0]: {"value": r[1], "confidence": r[2]} for r in rows}

    # ── Feedback Loop ────────────────────────────────────
    def feedback_loop(self, memory_id: str, useful: bool = True) -> dict:
        """Reinforce or penalize a memory based on utility feedback.
        - useful=True: increment confidence, reset decay timer
        - useful=False: decay faster, may be pruned
        Returns feedback delta."""
        with self._lock:
            row = self.conn.execute(
                "SELECT confidence, access_count, last_accessed FROM l1_atomic WHERE id=?",
                (memory_id,)
            ).fetchone()
            if not row:
                return {"id": memory_id, "found": False}

            conf, count, last_ts = row
            if useful:
                new_conf = min(1.0, (conf or 0.5) + 0.1)
                new_count = (count or 0) + 1
                self.conn.execute(
                    "UPDATE l1_atomic SET confidence=?, access_count=?, last_accessed=unixepoch() WHERE id=?",
                    (new_conf, new_count, memory_id)
                )
                delta = "+0.1"
            else:
                new_conf = max(0.0, (conf or 0.5) - 0.15)
                if new_conf < 0.1:
                    self.conn.execute("DELETE FROM l1_atomic WHERE id=?", (memory_id,))
                    self.conn.commit()
                    return {"id": memory_id, "pruned": True, "confidence": new_conf}
                self.conn.execute(
                    "UPDATE l1_atomic SET confidence=? WHERE id=?", (new_conf, memory_id)
                )
                delta = "-0.15"

            self.conn.commit()
            return {"id": memory_id, "confidence": new_conf, "delta": delta, "access_count": new_count}

    def reinforce_context(self, query: str) -> dict:
        """Reinforce all memories related to a successful query."""
        with self._lock:
            cutoff = int(time.time()) - 300
            recent = self.conn.execute(
                "SELECT id, content FROM l1_atomic WHERE last_accessed > ?", (cutoff,)
            ).fetchall()
            reinforced = 0
            for row in recent:
                if any(word in (row[1] or "").lower() for word in query.lower().split()):
                    self.feedback_loop(row[0], useful=True)
                    reinforced += 1
            return {"reinforced": reinforced, "total_recent": len(recent)}

    # ── Utility ─────────────────────────────────────
    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "l0_raw": self.conn.execute("SELECT COUNT(*) FROM l0_raw").fetchone()[0],
                "l1_atomic": self.conn.execute("SELECT COUNT(*) FROM l1_atomic").fetchone()[0],
                "l2_scenario": self.conn.execute("SELECT COUNT(*) FROM l2_scenario").fetchone()[0],
                "l3_profile": self.conn.execute("SELECT COUNT(*) FROM l3_profile").fetchone()[0],
            }

    def clear(self) -> None:
        with self._lock:
            for table in ["l0_raw", "l1_atomic", "l2_scenario", "l3_profile"]:
                self.conn.execute(f"DELETE FROM {table}")
            self.conn.commit()
        self._l0_count = 0
        self._l2_count = 0

    def _llm_extract(self, prompt: str) -> list[str]:
        try:
            import sys; sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
            from fangbridge.core.gateway import llm_gateway_call
            resp = llm_gateway_call(prompt, provider="gemini")
            lines = [l.strip("-* ") for l in resp.split("\n") if l.strip().startswith("-")]
            return lines[:3] if lines else [resp[:100]]
        except Exception:
            return [prompt[:100]]


_tiered_memory: TieredMemory | None = None


def get_tiered_memory() -> TieredMemory:
    global _tiered_memory
    if _tiered_memory is None:
        _tiered_memory = TieredMemory()
    return _tiered_memory
