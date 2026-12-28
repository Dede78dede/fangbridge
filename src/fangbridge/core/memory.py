"""FangBridge legacy episodic memory.

Engram is the canonical cross-session decision store.  This SQLite store is
an opt-in legacy episodic layer.  Retention is dry-run by default and never
physically deletes rows; explicit apply archives with reason/audit fields.
Async methods run SQLite/embedding work in a worker thread.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import re
import sqlite3
import threading
import time
from typing import Any, Final

from fangbridge.core.db import ensure_memories_fts
from fangbridge.memory_storage import (
    apply_recall_budget,
    content_hash,
    migrate_memory_db,
)
from fangbridge.utils.embedding import EMBEDDING_DIM, cosine_sim
from fangbridge.utils.embedding import embed as semantic_embed
from fangbridge.utils.logging import init_logger

DECAY_TAU_HOURS: Final[float] = 24.0
RECALL_BUDGET_TOKENS: Final[int] = 800


class MemoryStore:
    """Legacy episodic memory with FTS5 + semantic retrieval."""

    def __init__(self, db_path: str = "~/.deepseek/data/memory.db"):
        self.db_path = os.path.expanduser(db_path)
        self.conn: sqlite3.Connection | None = None
        self._lock = threading.Lock()
        self.migration: dict[str, Any] | None = None
        self._init_db()

    def _init_db(self) -> None:
        parent = os.path.dirname(self.db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        # Additive migration; an existing DB is backed up first.  This does
        # not merge fangbridge.db/Engram or delete/rewrite memory content.
        self.migration = migrate_memory_db(self.db_path, dry_run=False)
        self.conn = sqlite3.connect(
            self.db_path, check_same_thread=False, timeout=5)
        self.conn.execute("PRAGMA busy_timeout=5000")
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA recursive_triggers=ON")
        ensure_memories_fts(self.conn)
        try:
            os.chmod(self.db_path, 0o600)
        except OSError:
            pass

    def close(self) -> None:
        """Chiude la connessione SQLite; idempotente, ownership esplicita."""
        with self._lock:
            if self.conn is not None:
                self.conn.close()
                self.conn = None

    def __enter__(self) -> "MemoryStore":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _columns(self) -> set[str]:
        assert self.conn is not None
        return {r[1] for r in self.conn.execute("PRAGMA table_info(memories)")}

    def _store_sync(self, content: str, confidence: float = 1.0,
                    collection: str = "observation", trace: str = "hippocampal",
                    memory_id: str | None = None,
                    topic_key: str | None = None) -> str:
        digest = content_hash(content)
        now = time.time()
        with self._lock:
            assert self.conn is not None
            cols = self._columns()
            if memory_id is None and "content_hash" in cols:
                row = self.conn.execute(
                    "SELECT id FROM memories WHERE content_hash=? AND collection=? "
                    "AND deleted=0 ORDER BY updated_at DESC LIMIT 1",
                    (digest, collection)).fetchone()
                if row:
                    self.conn.execute(
                        "UPDATE memories SET access_count=access_count+1, "
                        "last_access=?, confidence=MAX(confidence, ?) WHERE id=?",
                        (now, confidence, row[0]))
                    self.conn.commit()
                    return str(row[0])
            mid = memory_id or hashlib.sha256(
                f"{content}{now}".encode()).hexdigest()[:16]
            emb = json.dumps(semantic_embed(content))
            values: dict[str, Any] = {
                "id": mid, "content": content, "embedding": emb,
                "confidence": confidence, "collection": collection,
                "created_at": now, "updated_at": now, "access_count": 1,
                "last_access": now, "deleted": 0, "tags": "[]",
                "linked_ids": "[]", "trace": trace, "consolidation_count": 0,
                "content_hash": digest, "topic_key": topic_key,
                "deleted_reason": None, "deleted_at": None, "archived_at": None,
            }
            use = [c for c in values if c in cols]
            placeholders = ",".join("?" for _ in use)
            updates = ",".join(
                f"{c}=excluded.{c}" for c in use
                if c not in {"id", "created_at", "access_count"})
            self.conn.execute(
                f"INSERT INTO memories({','.join(use)}) VALUES({placeholders}) "
                f"ON CONFLICT(id) DO UPDATE SET {updates}",
                [values[c] for c in use])
            self.conn.commit()
            return mid

    async def store(self, content: str, confidence: float = 1.0,
                    collection: str = "observation", trace: str = "hippocampal",
                    memory_id: str | None = None,
                    topic_key: str | None = None) -> str:
        return await asyncio.to_thread(
            self._store_sync, content, confidence, collection, trace,
            memory_id, topic_key)

    def _search_sync(self, query: str, top_k: int = 10,
                     budget_tokens: int = RECALL_BUDGET_TOKENS) -> list[dict[str, Any]]:
        top_k = max(1, min(int(top_k), 50))
        terms = re.findall(r"[\w]+", query.lower(), flags=re.UNICODE)[:8]
        with self._lock:
            assert self.conn is not None
            cols = self._columns()
            extra = "".join(
                f", m.{c}" if c in cols else f", NULL AS {c}"
                for c in ("content_hash", "topic_key", "updated_at"))
            rows: list[Any] = []
            if terms:
                match = " OR ".join(f'"{t}"' for t in terms)
                try:
                    rows = self.conn.execute(
                        "SELECT m.id,m.content,m.confidence,m.collection,m.trace"
                        + extra +
                        " FROM memories_fts f JOIN memories m ON m.id=f.id "
                        "WHERE memories_fts MATCH ? AND m.deleted=0 "
                        "ORDER BY rank, m.confidence DESC, m.updated_at DESC LIMIT ?",
                        (match, top_k * 3)).fetchall()
                except sqlite3.Error:
                    rows = []
                if not rows:
                    like = " OR ".join("content LIKE ?" for _ in terms)
                    extra_plain = extra.replace("m.", "")
                    rows = self.conn.execute(
                        "SELECT id,content,confidence,collection,trace"
                        + extra_plain +
                        f" FROM memories WHERE deleted=0 AND ({like}) "
                        "ORDER BY confidence DESC,last_access DESC LIMIT ?",
                        [f"%{t}%" for t in terms] + [top_k * 3]).fetchall()
            if not rows and not terms:
                extra_plain = extra.replace("m.", "")
                rows = self.conn.execute(
                    "SELECT id,content,confidence,collection,trace"
                    + extra_plain +
                    " FROM memories WHERE deleted=0 "
                    "ORDER BY confidence DESC,last_access DESC LIMIT ?",
                    (top_k * 3,)).fetchall()
        items = [{
            "id": r[0], "content": r[1], "confidence": r[2],
            "collection": r[3], "trace": r[4], "content_hash": r[5],
            "topic_key": r[6], "updated_at": r[7],
        } for r in rows]
        return apply_recall_budget(items, budget_tokens=budget_tokens, top_k=top_k)

    async def search(self, query: str, top_k: int = 10,
                     budget_tokens: int = RECALL_BUDGET_TOKENS) -> list[dict[str, Any]]:
        return await asyncio.to_thread(self._search_sync, query, top_k, budget_tokens)

    def _update_sync(self, memory_id: str, content: str) -> bool:
        emb = json.dumps(semantic_embed(content))
        with self._lock:
            assert self.conn is not None
            cols = self._columns()
            assignments = "content=?,embedding=?,updated_at=?,deleted=0"
            params: list[Any] = [content, emb, time.time()]
            if "content_hash" in cols:
                assignments += ",content_hash=?"
                params.append(content_hash(content))
            if "deleted_reason" in cols:
                assignments += ",deleted_reason=NULL,deleted_at=NULL,archived_at=NULL"
            params.append(memory_id)
            cur = self.conn.execute(
                f"UPDATE memories SET {assignments} WHERE id=?", params)
            self.conn.commit()
            return cur.rowcount > 0

    async def update(self, memory_id: str, content: str) -> bool:
        return await asyncio.to_thread(self._update_sync, memory_id, content)

    def _semantic_search_sync(self, query: str, top_k: int = 10,
                              budget_tokens: int = RECALL_BUDGET_TOKENS) -> list[dict[str, Any]]:
        top_k = max(1, min(int(top_k), 50))
        q_emb = semantic_embed(query)
        with self._lock:
            assert self.conn is not None
            cols = self._columns()
            extra = "".join(
                f",{c}" if c in cols else f",NULL AS {c}"
                for c in ("content_hash", "topic_key", "confidence", "collection"))
            rows = self.conn.execute(
                "SELECT id,content,embedding" + extra +
                " FROM memories WHERE deleted=0 "
                "ORDER BY COALESCE(updated_at,last_access,created_at) DESC LIMIT 500"
            ).fetchall()
        results = []
        for row in rows:
            try:
                mem_emb = json.loads(row[2]) if row[2] else []
                if len(mem_emb) == EMBEDDING_DIM:
                    results.append({
                        "id": row[0], "content": row[1],
                        "similarity": cosine_sim(q_emb, mem_emb),
                        "content_hash": row[3], "topic_key": row[4],
                        "confidence": row[5], "collection": row[6],
                    })
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return apply_recall_budget(results, budget_tokens=budget_tokens, top_k=top_k)

    async def semantic_search(self, query: str, top_k: int = 10,
                              budget_tokens: int = RECALL_BUDGET_TOKENS) -> list[dict[str, Any]]:
        return await asyncio.to_thread(
            self._semantic_search_sync, query, top_k, budget_tokens)

    async def hybrid_search(self, query: str, top_k: int = 10,
                            budget_tokens: int = RECALL_BUDGET_TOKENS) -> list[dict[str, Any]]:
        kw_results = await self.search(query, top_k=50, budget_tokens=100000)
        sem_results = await self.semantic_search(query, top_k=50, budget_tokens=100000)
        rrf_scores: dict[str, float] = {}
        by_id: dict[str, dict[str, Any]] = {}
        for rank, item in enumerate(kw_results):
            by_id[item["id"]] = item
            rrf_scores[item["id"]] = rrf_scores.get(item["id"], 0) + 1.0 / (61 + rank)
        for rank, item in enumerate(sem_results):
            by_id.setdefault(item["id"], item)
            rrf_scores[item["id"]] = rrf_scores.get(item["id"], 0) + 1.0 / (61 + rank)
        merged = []
        for mid, score in sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True):
            item = dict(by_id[mid])
            item["rrf_score"] = score
            merged.append(item)
        return apply_recall_budget(merged, budget_tokens=budget_tokens, top_k=top_k)

    def _stats_sync(self) -> dict[str, Any]:
        with self._lock:
            assert self.conn is not None
            total = self.conn.execute(
                "SELECT COUNT(*) FROM memories WHERE deleted=0").fetchone()[0]
            deleted = self.conn.execute(
                "SELECT COUNT(*) FROM memories WHERE deleted!=0").fetchone()[0]
            collections = self.conn.execute(
                "SELECT collection,COUNT(*) FROM memories WHERE deleted=0 "
                "GROUP BY collection").fetchall()
            version = self.conn.execute("PRAGMA user_version").fetchone()[0]
            return {
                "total": total,
                "deleted": deleted,
                "collections": dict(collections),
                "db": os.path.basename(self.db_path),
                "schema_version": version,
                "owner": "legacy-episodic-memory",
            }

    async def stats(self) -> dict[str, Any]:
        return await asyncio.to_thread(self._stats_sync)

    def _consolidate_sync(self) -> dict[str, int]:
        now = time.time()
        with self._lock:
            assert self.conn is not None
            rows = self.conn.execute(
                "SELECT id FROM memories WHERE deleted=0 AND trace='hippocampal' "
                "AND access_count>=3 AND created_at<?", (now - 3600,)).fetchall()
            for row in rows:
                self.conn.execute(
                    "UPDATE memories SET trace='neocortical',"
                    "consolidation_count=consolidation_count+1,updated_at=? WHERE id=?",
                    (now, row[0]))
            self.conn.commit()
        return {"hippocampal_to_neocortical": len(rows)}

    async def consolidate(self) -> dict[str, int]:
        return await asyncio.to_thread(self._consolidate_sync)

    def _decay_sync(self, tau: float = DECAY_TAU_HOURS, *,
                    dry_run: bool = True, apply: bool = False,
                    reason: str = "retention-decay") -> dict[str, Any]:
        """Archive only low-confidence, low-access, very old rows on apply."""
        now = time.time()
        candidates: list[str] = []
        with self._lock:
            assert self.conn is not None
            rows = self.conn.execute(
                "SELECT id,created_at,confidence,access_count FROM memories "
                "WHERE deleted=0").fetchall()
            for mid, created_at, confidence, access_count in rows:
                if not created_at:
                    continue
                weight = math.exp(-max(now - created_at, 0) / 3600 / tau) if tau > 0 else 0
                if weight < 0.05 and (confidence or 0) < 0.5 and (access_count or 0) < 3:
                    candidates.append(str(mid))
            applied = bool(apply and not dry_run)
            if applied and candidates:
                cols = self._columns()
                assignments = "deleted=1"
                params: list[Any] = []
                if "deleted_reason" in cols:
                    assignments += ",deleted_reason=?"
                    params.append(reason)
                if "deleted_at" in cols:
                    assignments += ",deleted_at=?"
                    params.append(now)
                if "archived_at" in cols:
                    assignments += ",archived_at=?"
                    params.append(now)
                self.conn.executemany(
                    f"UPDATE memories SET {assignments} WHERE id=? AND deleted=0",
                    [tuple(params + [mid]) for mid in candidates])
                self.conn.commit()
        return {
            "decayed": len(candidates) if applied else 0,
            "candidates": len(candidates),
            "candidate_ids": candidates[:50],
            "applied": applied,
            "dry_run": not applied,
            "physical_delete": False,
            "reason": reason,
        }

    async def decay(self, tau: float = DECAY_TAU_HOURS, *,
                    dry_run: bool = True, apply: bool = False,
                    reason: str = "retention-decay") -> dict[str, Any]:
        return await asyncio.to_thread(
            self._decay_sync, tau, dry_run=dry_run, apply=apply, reason=reason)

    def _restore_sync(self, memory_ids: list[str]) -> dict[str, int]:
        with self._lock:
            assert self.conn is not None
            cols = self._columns()
            assignments = "deleted=0"
            if "deleted_reason" in cols:
                assignments += ",deleted_reason=NULL"
            if "deleted_at" in cols:
                assignments += ",deleted_at=NULL"
            if "archived_at" in cols:
                assignments += ",archived_at=NULL"
            cur = self.conn.executemany(
                f"UPDATE memories SET {assignments} WHERE id=?",
                [(mid,) for mid in memory_ids])
            self.conn.commit()
            return {"restored": max(cur.rowcount, 0)}

    async def restore(self, memory_ids: list[str]) -> dict[str, int]:
        return await asyncio.to_thread(self._restore_sync, memory_ids)


_memory_store: MemoryStore | None = None


def get_memory() -> MemoryStore:
    init_logger("memory")
    global _memory_store
    if _memory_store is None:
        _memory_store = MemoryStore()
    return _memory_store
