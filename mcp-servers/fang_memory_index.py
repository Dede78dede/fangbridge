#!/usr/bin/env python3
"""FangBridge shared memory index layer (Fase 33, stdlib only).

Single canonical implementation used by the standalone MCP servers in
this directory for two former tech debts:

1. FTS5 index over ``memories`` as an *external-content* table kept in
   sync by triggers (insert / update-of-content / delete), so an edit
   is searchable under the new text only.  The index contains every
   row, including soft-deleted ones (``deleted=1``): that is what
   keeps the thorough ``integrity-check`` (rank=1) valid, because it
   compares the index against the content table.  Readers must filter
   ``deleted=0`` with a JOIN on ``memories``.
   Writers must either use UPSERT or enable
   ``PRAGMA recursive_triggers=ON`` on their connection: with plain
   ``INSERT OR REPLACE`` and recursive triggers off, SQLite does not
   fire the DELETE trigger for the replaced row and the external
   index is corrupted (verified empirically, Fase 33).

2. Persistent embedding cache in SQLite keyed by
   ``sha256(model + "\\0" + text)`` with write-through persistence,
   per-model invalidation and a hard cap on the number of rows
   (least-recently-used eviction).  Legacy rows written before Fase 33
   (``sha256(text)[:16]``, no model column) are still recognised for
   the legacy model and migrated to the new key on first hit.

The ``src/fangbridge`` package cannot import this flat module (the MCP
servers run standalone), so ``src/fangbridge/core/db.py`` and
``src/fangbridge/core/memory.py`` carry the same DDL; the Fase 33
tests assert both paths create the same triggers.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from collections.abc import Callable

# ---------------------------------------------------------------- FTS5

FTS_TABLE = "memories_fts"
FTS_TRIGGERS = ("memories_fts_ai", "memories_fts_ad", "memories_fts_au")

_FTS_DDL = (
    "CREATE VIRTUAL TABLE memories_fts USING fts5("
    "id, content, content='memories', content_rowid='rowid')"
)

_TRIGGER_DDL = (
    """CREATE TRIGGER memories_fts_ai AFTER INSERT ON memories BEGIN
         INSERT INTO memories_fts(rowid, id, content)
         VALUES (new.rowid, new.id, new.content);
       END""",
    """CREATE TRIGGER memories_fts_ad AFTER DELETE ON memories BEGIN
         INSERT INTO memories_fts(memories_fts, rowid, id, content)
         VALUES ('delete', old.rowid, old.id, old.content);
       END""",
    # Only content/id edits churn the index; access_count, confidence,
    # trace and the soft-delete flag do not (readers filter deleted=0).
    """CREATE TRIGGER memories_fts_au
       AFTER UPDATE OF content, id ON memories BEGIN
         INSERT INTO memories_fts(memories_fts, rowid, id, content)
         VALUES ('delete', old.rowid, old.id, old.content);
         INSERT INTO memories_fts(rowid, id, content)
         VALUES (new.rowid, new.id, new.content);
       END""",
)


def _fts_is_external_content(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (FTS_TABLE,),
    ).fetchone()
    if row is None or not row[0]:
        return False
    sql = row[0].lower().replace('"', "'").replace(" ", "")
    return "content='memories'" in sql


def ensure_memories_fts(conn: sqlite3.Connection) -> dict:
    """Create/migrate ``memories_fts`` to external-content + triggers.

    Idempotent.  ``memories`` must already exist.  A legacy standalone
    FTS table (pre-Fase 33, manually maintained, possibly stale or
    orphaned) is dropped and rebuilt from ``memories``; that rebuild
    is the migration and also repairs missing/orphan entries.
    Returns a small report dict; commits on success.
    """
    conn.execute("PRAGMA recursive_triggers=ON")
    migrated = False
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (FTS_TABLE,),
    ).fetchone()
    if exists and not _fts_is_external_content(conn):
        for trigger in FTS_TRIGGERS:
            conn.execute(f"DROP TRIGGER IF EXISTS {trigger}")
        conn.execute(f"DROP TABLE {FTS_TABLE}")
        exists = None
        migrated = True
    if not exists:
        conn.execute(_FTS_DDL)
        conn.execute("INSERT INTO memories_fts(memories_fts) VALUES('rebuild')")
        migrated = True
    # (Re)create triggers so a partially migrated DB converges.
    for trigger, ddl in zip(FTS_TRIGGERS, _TRIGGER_DDL):
        conn.execute(f"DROP TRIGGER IF EXISTS {trigger}")
        conn.execute(ddl)
    conn.commit()
    indexed = conn.execute(f"SELECT COUNT(*) FROM {FTS_TABLE}").fetchone()[0]
    total = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
    return {"migrated": migrated, "indexed": indexed, "memories": total}


def fts_integrity_check(conn: sqlite3.Connection) -> bool:
    """Thorough FTS5 integrity check (index vs content table).

    Raises ``sqlite3.DatabaseError`` if the index is inconsistent.
    """
    conn.execute(
        "INSERT INTO memories_fts(memories_fts, rank) VALUES('integrity-check', 1)"
    )
    return True


# ------------------------------------------------------- embedding cache

EMB_CACHE_TABLE = "embedding_cache"
DEFAULT_CACHE_CAP = 500
# Model identity of every vector written before Fase 33 by
# fangbridge_memory.Embedder (deterministic 3072-dim hash vector).
LEGACY_EMBED_MODEL = "hash-3072-v1"


def embedding_cache_key(model: str, text: str) -> str:
    """Cache key: full sha256 over model + NUL + text."""
    return hashlib.sha256(f"{model}\0{text}".encode()).hexdigest()


def legacy_embedding_cache_key(text: str) -> str:
    """Pre-Fase 33 key: sha256(text) truncated to 16 hex chars."""
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def ensure_embedding_cache(conn: sqlite3.Connection) -> None:
    """Create the cache table, adding Fase 33 columns if missing."""
    conn.execute(
        f"CREATE TABLE IF NOT EXISTS {EMB_CACHE_TABLE} "
        "(text_hash TEXT PRIMARY KEY, embedding BLOB, created_at REAL, "
        "model TEXT, last_access REAL)"
    )
    cols = {row[1] for row in conn.execute(f"PRAGMA table_info({EMB_CACHE_TABLE})")}
    if "model" not in cols:
        conn.execute(f"ALTER TABLE {EMB_CACHE_TABLE} ADD COLUMN model TEXT")
    if "last_access" not in cols:
        conn.execute(f"ALTER TABLE {EMB_CACHE_TABLE} ADD COLUMN last_access REAL")
    conn.commit()


class PersistentEmbeddingCache:
    """Write-through SQLite embedding cache with cap and invalidation.

    ``conn`` is shared with the owner (the memory server keeps one
    connection); every ``put`` commits immediately, so a crash or a
    killed MCP process no longer loses the cache (the old code only
    flushed at exit / on manual ``memory_persist``).
    """

    def __init__(
        self,
        conn: sqlite3.Connection,
        model: str,
        cap: int = DEFAULT_CACHE_CAP,
        legacy_model: str | None = LEGACY_EMBED_MODEL,
    ) -> None:
        self.conn = conn
        self.model = model
        self.cap = max(1, cap)
        self.legacy_model = legacy_model
        self.hits = 0
        self.misses = 0
        ensure_embedding_cache(conn)

    # -- internals -----------------------------------------------------
    def _fetch(self, key: str) -> list[float] | None:
        row = self.conn.execute(
            f"SELECT embedding FROM {EMB_CACHE_TABLE} WHERE text_hash=?", (key,)
        ).fetchone()
        if row is None:
            return None
        try:
            vec = json.loads(row[0].decode() if isinstance(row[0], bytes) else row[0])
        except (ValueError, TypeError, AttributeError):
            return None
        return vec if isinstance(vec, list) and vec else None

    def _store(self, key: str, model: str, vec: list[float]) -> None:
        now = time.time()
        self.conn.execute(
            f"INSERT INTO {EMB_CACHE_TABLE} "
            "(text_hash, embedding, created_at, model, last_access) "
            "VALUES (?,?,?,?,?) "
            "ON CONFLICT(text_hash) DO UPDATE SET embedding=excluded.embedding, "
            "model=excluded.model, last_access=excluded.last_access",
            (key, json.dumps(vec), now, model, now),
        )

    def prune(self) -> int:
        """Enforce the row cap, evicting least-recently-used first."""
        count = self.conn.execute(
            f"SELECT COUNT(*) FROM {EMB_CACHE_TABLE}"
        ).fetchone()[0]
        excess = count - self.cap
        if excess <= 0:
            return 0
        self.conn.execute(
            f"DELETE FROM {EMB_CACHE_TABLE} WHERE text_hash IN ("
            f"  SELECT text_hash FROM {EMB_CACHE_TABLE} "
            "  ORDER BY COALESCE(last_access, created_at, 0) ASC LIMIT ?)",
            (excess,),
        )
        self.conn.commit()
        return excess

    # -- public API ----------------------------------------------------
    def get(self, text: str, model: str | None = None) -> list[float] | None:
        model = model or self.model
        key = embedding_cache_key(model, text)
        vec = self._fetch(key)
        if vec is not None:
            self.conn.execute(
                f"UPDATE {EMB_CACHE_TABLE} SET last_access=? WHERE text_hash=?",
                (time.time(), key),
            )
            self.conn.commit()
            self.hits += 1
            return vec
        # Legacy row (pre-Fase 33 key, no model): only valid for the
        # legacy model; migrate it to the new key on hit.
        if self.legacy_model is not None and model == self.legacy_model:
            legacy_key = legacy_embedding_cache_key(text)
            vec = self._fetch(legacy_key)
            if vec is not None:
                self._store(key, model, vec)
                self.conn.execute(
                    f"DELETE FROM {EMB_CACHE_TABLE} WHERE text_hash=?",
                    (legacy_key,),
                )
                self.conn.commit()
                self.hits += 1
                return vec
        self.misses += 1
        return None

    def put(self, text: str, vec: list[float], model: str | None = None) -> None:
        model = model or self.model
        self._store(embedding_cache_key(model, text), model, vec)
        self.conn.commit()
        self.prune()

    def get_or_compute(
        self,
        text: str,
        compute: Callable[[str], list[float]],
        model: str | None = None,
    ) -> list[float]:
        vec = self.get(text, model=model)
        if vec is not None:
            return vec
        vec = compute(text)
        self.put(text, vec, model=model)
        return vec

    def invalidate(self, text: str, model: str | None = None) -> int:
        """Drop one text (all models if ``model`` is None)."""
        keys = []
        if model is not None:
            keys.append(embedding_cache_key(model, text))
        else:
            # Keys are one-way hashes: without a model list we can only
            # drop the current + legacy model entries for this text.
            keys.append(embedding_cache_key(self.model, text))
            if self.legacy_model:
                keys.append(embedding_cache_key(self.legacy_model, text))
        keys.append(legacy_embedding_cache_key(text))
        cur = self.conn.executemany(
            f"DELETE FROM {EMB_CACHE_TABLE} WHERE text_hash=?",
            [(k,) for k in keys],
        )
        self.conn.commit()
        return cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0

    def invalidate_model(self, model: str | None = None) -> int:
        """Drop every vector of a model (e.g. after a model change)."""
        model = model or self.model
        if self.legacy_model is not None and model == self.legacy_model:
            cur = self.conn.execute(
                f"DELETE FROM {EMB_CACHE_TABLE} WHERE model=? OR model IS NULL",
                (model,),
            )
        else:
            cur = self.conn.execute(
                f"DELETE FROM {EMB_CACHE_TABLE} WHERE model=?", (model,)
            )
        self.conn.commit()
        return cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0

    def warm(self, limit: int | None = None) -> dict[str, list[float]]:
        """Most-recent entries as {cache_key: vector} for RAM warm-up.

        Legacy rows keep their legacy key so the owner can recognise
        and migrate them on hit.
        """
        rows = self.conn.execute(
            f"SELECT text_hash, embedding FROM {EMB_CACHE_TABLE} "
            "ORDER BY COALESCE(last_access, created_at, 0) DESC LIMIT ?",
            (limit or self.cap,),
        ).fetchall()
        out: dict[str, list[float]] = {}
        for key, blob in rows:
            try:
                vec = json.loads(blob.decode() if isinstance(blob, bytes) else blob)
            except (ValueError, TypeError, AttributeError):
                continue
            if isinstance(vec, list) and vec:
                out[key] = vec
        return out

    def stats(self) -> dict:
        count = self.conn.execute(
            f"SELECT COUNT(*) FROM {EMB_CACHE_TABLE}"
        ).fetchone()[0]
        legacy = self.conn.execute(
            f"SELECT COUNT(*) FROM {EMB_CACHE_TABLE} WHERE model IS NULL"
        ).fetchone()[0]
        return {
            "model": self.model,
            "persisted": count,
            "legacy_rows": legacy,
            "cap": self.cap,
            "hits": self.hits,
            "misses": self.misses,
        }
