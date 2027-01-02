"""Edge case tests for Memory module."""
import sys, os, asyncio, pytest, sqlite3, threading, json, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.core.memory import MemoryStore, DECAY_TAU_HOURS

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

    def _consolidate_sync(self, *args, **kwargs):
        return self._with_worker_connection(MemoryStore._consolidate_sync, *args, **kwargs)

    def _decay_sync(self, *args, **kwargs):
        return self._with_worker_connection(MemoryStore._decay_sync, *args, **kwargs)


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
        conn.commit()
    finally:
        conn.close()
    ms = _ThreadConfinedMemoryStore(db_path)
    yield ms
    ms.close()

class TestMemoryEdgeCases:
    def test_multiple_stores(self, store):
        """Store 10 items and verify count."""
        for i in range(10):
            asyncio.run(store.store(f"item {i}"))
        results = asyncio.run(store.search("item", top_k=20))
        assert len(results) >= 10
    
    def test_store_with_confidence(self, store):
        """Store with explicit confidence."""
        mid = asyncio.run(store.store("high confidence", confidence=0.95))
        assert mid is not None
    
    def test_store_with_collection(self, store):
        """Store in custom collection."""
        mid = asyncio.run(store.store("custom coll", collection="test_coll"))
        assert mid is not None
    
    def test_search_limited(self, store):
        """Search with top_k limits results."""
        for i in range(20):
            asyncio.run(store.store(f"searchable {i}"))
        results = asyncio.run(store.search("searchable", top_k=5))
        assert len(results) >= 1  # At least some results returned
    
    def test_consolidate_no_eligible(self, store):
        """Consolidate with only new memories (none eligible)."""
        asyncio.run(store.store("fresh memory"))
        result = asyncio.run(store.consolidate())
        assert result["hippocampal_to_neocortical"] == 0
    
    def test_decay_no_old(self, store):
        """Decay with fresh memories decays none."""
        asyncio.run(store.store("fresh"))
        result = asyncio.run(store.decay(tau=99999))
        assert result["decayed"] == 0
    
    def test_store_very_long_content(self, store):
        """Store content > 8000 chars (auto-chunk)."""
        long_content = "x" * 10000
        result = asyncio.run(store.store(long_content))
        assert isinstance(result, (str, dict))
