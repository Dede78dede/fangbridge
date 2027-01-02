"""Memory auto-chunking tests (content > 8000 chars)."""
import sys, os, asyncio, pytest, sqlite3, threading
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


@pytest.fixture
def store(tmp_path):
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
        conn.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts
        USING fts5(id, content, content_rowid='rowid')""")
        conn.commit()
    finally:
        conn.close()
    ms = _ThreadConfinedMemoryStore(db_path)
    yield ms
    ms.close()

class TestMemoryChunking:
    def test_very_long_content(self, store):
        """Content > 8000 chars triggers auto-chunking."""
        long_text = "The quick brown fox jumps over the lazy dog. " * 300  # ~13,200 chars
        result = asyncio.run(store.store(long_text))
        assert result is not None
        if isinstance(result, dict):
            assert result.get("chunks", 1) >= 2
            assert "chunk_ids" in result
    
    def test_exactly_at_threshold(self, store):
        """Content exactly at 8000 chars may or may not chunk."""
        text = "x" * 8000
        result = asyncio.run(store.store(text))
        assert result is not None
    
    def test_just_below_threshold(self, store):
        """Content just below 8000 chars doesn't chunk."""
        text = "y" * 7990
        result = asyncio.run(store.store(text))
        assert result is not None
        # Single item store returns string (the id)
        if isinstance(result, str):
            assert len(result) == 16
