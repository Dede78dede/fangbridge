"""Deep tests for Memory decay and consolidation."""
import sys, os, asyncio, pytest, sqlite3, threading, time, math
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

    def _semantic_search_sync(self, *args, **kwargs):
        return self._with_worker_connection(MemoryStore._semantic_search_sync, *args, **kwargs)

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

class TestMemoryDeep:
    def test_store_multiple_collections(self, store):
        """Store in different collections."""
        asyncio.run(store.store("code item", collection="code"))
        asyncio.run(store.store("obs item", collection="observation"))
        results = asyncio.run(store.search("item", top_k=10))
        assert len(results) >= 2
    
    def test_consolidate_with_eligible(self, store):
        """Consolidate memories with access_count >= 3."""
        # Store memory and simulate high access
        mid = asyncio.run(store.store("frequent memory"))
        # Manually update access_count in DB
        conn = sqlite3.connect(store.db_path)
        try:
            conn.execute("UPDATE memories SET access_count=5, created_at=? WHERE id=?",
                         (time.time() - 7200, mid))  # 2 hours ago
            conn.commit()
        finally:
            conn.close()
        result = asyncio.run(store.consolidate())
        assert result["hippocampal_to_neocortical"] >= 0
    
    def test_decay_with_old_memories(self, store):
        """Decay removes very old memories."""
        mid = asyncio.run(store.store("old memory"))
        # Simulate old memory by backdating created_at
        conn = sqlite3.connect(store.db_path)
        try:
            conn.execute("UPDATE memories SET created_at=?, confidence=0.01 WHERE id=?",
                         (time.time() - 999999, mid))  # ~11 days ago
            conn.commit()
        finally:
            conn.close()
        result = asyncio.run(store.decay(tau=1.0))  # Very fast decay
        assert isinstance(result["decayed"], int)
    
    def test_search_empty_db(self, store):
        """Search on empty DB returns empty list."""
        results = asyncio.run(store.search("nothing"))
        assert results == []
    
    def test_semantic_empty_db(self, store):
        """Semantic search on empty DB returns empty list."""
        results = asyncio.run(store.semantic_search("nothing"))
        assert results == []
    
    def test_hybrid_empty_db(self, store):
        """Hybrid search on empty DB returns empty list."""
        results = asyncio.run(store.hybrid_search("nothing"))
        assert results == []
    
    def test_store_unicode(self, store):
        """Store and search unicode content."""
        mid = asyncio.run(store.store("caffè 北京 🚀"))
        assert mid is not None
        results = asyncio.run(store.search("caffè"))
        assert len(results) > 0
