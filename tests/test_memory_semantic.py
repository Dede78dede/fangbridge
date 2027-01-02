"""Tests for Memory semantic + hybrid search."""
import sys, os, asyncio, pytest, sqlite3, threading, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.core.memory import MemoryStore

class _ThreadConfinedMemoryStore(MemoryStore):
    """Use a fresh default SQLite connection inside each async worker call."""
    def __init__(self, db_path):
        self.db_path = str(db_path)
        self._lock = threading.Lock()
        self._connection_local = threading.local()

    @property
    def conn(self):
        return getattr(self._connection_local, "connection", None)

    @conn.setter
    def conn(self, connection):
        self._connection_local.connection = connection

    def _with_worker_connection(self, method, *args, **kwargs):
        conn = sqlite3.connect(self.db_path)
        self.conn = conn
        try:
            return method(self, *args, **kwargs)
        finally:
            self.conn = None
            conn.close()

    def _store_sync(self, *args, **kwargs):
        return self._with_worker_connection(MemoryStore._store_sync, *args, **kwargs)

    def _search_sync(self, *args, **kwargs):
        return self._with_worker_connection(MemoryStore._search_sync, *args, **kwargs)

    def _semantic_search_sync(self, *args, **kwargs):
        return self._with_worker_connection(MemoryStore._semantic_search_sync, *args, **kwargs)


@pytest.fixture
def store(tmp_path):
    """Create MemoryStore with a private file DB and thread-confined workers."""
    db_path = tmp_path / "memory.sqlite3"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS memories(
        id TEXT PRIMARY KEY, content TEXT, embedding TEXT,
        confidence REAL DEFAULT 1.0, collection TEXT DEFAULT 'observation',
        created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0,
        last_access REAL, deleted INTEGER DEFAULT 0, tags TEXT,
        linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal',
        consolidation_count INTEGER DEFAULT 0
        )""")
        conn.commit()
    finally:
        conn.close()
    ms = _ThreadConfinedMemoryStore(db_path)
    yield ms
    ms.close()

class TestSemanticSearch:
    def test_semantic_search_returns_list(self, store):
        asyncio.run(store.store("hello world"))
        results = asyncio.run(store.semantic_search("hello"))
        assert isinstance(results, list)
    
    def test_hybrid_search_returns_merged(self, store):
        asyncio.run(store.store("Python programming language"))
        asyncio.run(store.store("Cooking Italian pasta recipe"))
        results = asyncio.run(store.hybrid_search("code development"))
        assert isinstance(results, list)
        assert "rrf_score" in results[0] if results else True
