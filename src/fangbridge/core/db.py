"""FangBridge Unified Database Pool - Single SQLite connection for all modules.

Fase 33: ``memories_fts`` is an external-content FTS5 table kept in
sync by triggers, and ``embedding_cache`` carries model/last_access
columns for the persistent cache.  The canonical implementation for
the standalone MCP servers is ``mcp-servers/fang_memory_index.py``;
this package cannot import that flat module, so the DDL is mirrored
here and the Fase 33 tests assert both paths converge.
"""
import os
import sqlite3
import threading
from typing import Any

DB_PATH = os.path.expanduser("~/.deepseek/data/fangbridge.db")
_pool: dict[str, Any] = {}
_lock = threading.Lock()

# Mirrors fang_memory_index._TRIGGER_DDL (keep in sync).
_FTS_TRIGGER_DDL = (
    ("memories_fts_ai",
     "CREATE TRIGGER memories_fts_ai AFTER INSERT ON memories BEGIN "
     "INSERT INTO memories_fts(rowid, id, content) "
     "VALUES (new.rowid, new.id, new.content); END"),
    ("memories_fts_ad",
     "CREATE TRIGGER memories_fts_ad AFTER DELETE ON memories BEGIN "
     "INSERT INTO memories_fts(memories_fts, rowid, id, content) "
     "VALUES ('delete', old.rowid, old.id, old.content); END"),
    ("memories_fts_au",
     "CREATE TRIGGER memories_fts_au AFTER UPDATE OF content, id ON memories BEGIN "
     "INSERT INTO memories_fts(memories_fts, rowid, id, content) "
     "VALUES ('delete', old.rowid, old.id, old.content); "
     "INSERT INTO memories_fts(rowid, id, content) "
     "VALUES (new.rowid, new.id, new.content); END"),
)


def ensure_memories_fts(conn: sqlite3.Connection) -> dict[str, Any]:
    """Create/migrate external-content FTS5 + sync triggers.

    Idempotent; a legacy standalone index is dropped and rebuilt from
    ``memories``.  The index includes soft-deleted rows (readers
    filter ``deleted=0``), which keeps the thorough integrity-check
    valid.  Writers should use UPSERT or recursive_triggers=ON.
    """
    conn.execute("PRAGMA recursive_triggers=ON")
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='memories_fts'"
    ).fetchone()
    migrated = False
    if row is not None:
        sql = (row[0] or "").lower().replace('"', "'").replace(" ", "")
        if "content='memories'" not in sql:
            for name, _ in _FTS_TRIGGER_DDL:
                conn.execute(f"DROP TRIGGER IF EXISTS {name}")
            conn.execute("DROP TABLE memories_fts")
            row = None
            migrated = True
    if row is None:
        conn.execute(
            "CREATE VIRTUAL TABLE memories_fts USING fts5("
            "id, content, content='memories', content_rowid='rowid')"
        )
        conn.execute("INSERT INTO memories_fts(memories_fts) VALUES('rebuild')")
        migrated = True
    for name, ddl in _FTS_TRIGGER_DDL:
        conn.execute(f"DROP TRIGGER IF EXISTS {name}")
        conn.execute(ddl)
    conn.commit()
    indexed = conn.execute("SELECT COUNT(*) FROM memories_fts").fetchone()[0]
    total = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
    return {"migrated": migrated, "indexed": indexed, "memories": total}


def ensure_embedding_cache(conn: sqlite3.Connection) -> None:
    """Create the persistent embedding cache table (Fase 33 columns)."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS embedding_cache("
        "text_hash TEXT PRIMARY KEY, embedding TEXT, created_at REAL, "
        "model TEXT, last_access REAL)"
    )
    cols = {r[1] for r in conn.execute("PRAGMA table_info(embedding_cache)")}
    if "model" not in cols:
        conn.execute("ALTER TABLE embedding_cache ADD COLUMN model TEXT")
    if "last_access" not in cols:
        conn.execute("ALTER TABLE embedding_cache ADD COLUMN last_access REAL")
    conn.commit()


def get_connection(name="main"):  # type: ignore[no-untyped-def]
    with _lock:
        if name not in _pool:
            conn = sqlite3.connect(DB_PATH, check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA cache_size=-8000")
            conn.execute("PRAGMA temp_store=MEMORY")
            conn.execute("PRAGMA mmap_size=268435456")
            # FTS sync triggers must fire on REPLACE-style writes too.
            conn.execute("PRAGMA recursive_triggers=ON")
            conn.row_factory = sqlite3.Row
            _pool[name] = conn
        return _pool[name]

def init_all_tables() -> dict[str, Any]:
    conn = get_connection()  # type: ignore[no-untyped-call]
    conn.execute("CREATE TABLE IF NOT EXISTS memories(id TEXT PRIMARY KEY, content TEXT, embedding TEXT, confidence REAL DEFAULT 1.0, collection TEXT DEFAULT 'observation', created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0, last_access REAL, deleted INTEGER DEFAULT 0, tags TEXT, linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal', consolidation_count INTEGER DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, summary TEXT, context TEXT, created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS registry(name TEXT PRIMARY KEY, status TEXT DEFAULT 'cold', last_used REAL, use_count INTEGER DEFAULT 0, priority INTEGER DEFAULT 5)")
    conn.execute("CREATE TABLE IF NOT EXISTS work_history(id TEXT PRIMARY KEY, task TEXT, priority INTEGER, payload TEXT, result TEXT, error TEXT, created_at REAL, completed_at REAL)")
    conn.commit()
    fts = ensure_memories_fts(conn)
    ensure_embedding_cache(conn)
    return {"db": DB_PATH, "tables": 5, "fts": fts}

def close_all() -> None:
    with _lock:
        for conn in _pool.values():
            conn.close()
        _pool.clear()
