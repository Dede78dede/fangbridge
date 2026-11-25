"""FangBridge Unified Database Pool - Single SQLite connection for all modules."""
import sqlite3, os, threading
from typing import Any

DB_PATH = os.path.expanduser("~/.deepseek/data/fangbridge.db")
_pool: dict[str, Any] = {}
_lock = threading.Lock()

def get_connection(name="main"):  # type: ignore[no-untyped-def]
    with _lock:
        if name not in _pool:
            conn = sqlite3.connect(DB_PATH, check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA cache_size=-8000")
            conn.execute("PRAGMA temp_store=MEMORY")
            conn.execute("PRAGMA mmap_size=268435456")
            conn.row_factory = sqlite3.Row
            _pool[name] = conn
        return _pool[name]

def init_all_tables() -> dict[str, Any]:
    conn = get_connection()  # type: ignore[no-untyped-call]
    conn.execute("CREATE TABLE IF NOT EXISTS memories(id TEXT PRIMARY KEY, content TEXT, embedding TEXT, confidence REAL DEFAULT 1.0, collection TEXT DEFAULT 'observation', created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0, last_access REAL, deleted INTEGER DEFAULT 0, tags TEXT, linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal', consolidation_count INTEGER DEFAULT 0)")
    conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(id, content, content_rowid='rowid')")
    conn.execute("CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, summary TEXT, context TEXT, created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS registry(name TEXT PRIMARY KEY, status TEXT DEFAULT 'cold', last_used REAL, use_count INTEGER DEFAULT 0, priority INTEGER DEFAULT 5)")
    conn.execute("CREATE TABLE IF NOT EXISTS embedding_cache(text_hash TEXT PRIMARY KEY, embedding TEXT, created_at REAL)")
    conn.execute("CREATE TABLE IF NOT EXISTS work_history(id TEXT PRIMARY KEY, task TEXT, priority INTEGER, payload TEXT, result TEXT, error TEXT, created_at REAL, completed_at REAL)")
    conn.commit()
    return {"db": DB_PATH, "tables": 5}

def close_all() -> None:
    with _lock:
        for conn in _pool.values():
            conn.close()
        _pool.clear()
