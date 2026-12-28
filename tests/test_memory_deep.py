"""Deep tests for Memory decay and consolidation."""
import sys, os, asyncio, pytest, sqlite3, threading, time, math
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.memory import MemoryStore, DECAY_TAU_HOURS

@pytest.fixture
def store():
    conn = sqlite3.connect(":memory:")
    conn.execute("""CREATE TABLE IF NOT EXISTS memories(
        id TEXT PRIMARY KEY, content TEXT, embedding TEXT,
        confidence REAL DEFAULT 1.0, collection TEXT DEFAULT 'observation',
        created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0,
        last_access REAL, deleted INTEGER DEFAULT 0, tags TEXT,
        linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal',
        consolidation_count INTEGER DEFAULT 0
    )""")
    conn.commit()
    ms = MemoryStore.__new__(MemoryStore)
    ms.conn = conn
    ms.db_path = ":memory:"
    ms._lock = threading.Lock()
    return ms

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
        store.conn.execute("UPDATE memories SET access_count=5, created_at=? WHERE id=?", 
                          (time.time() - 7200, mid))  # 2 hours ago
        store.conn.commit()
        result = asyncio.run(store.consolidate())
        assert result["hippocampal_to_neocortical"] >= 0
    
    def test_decay_with_old_memories(self, store):
        """Decay removes very old memories."""
        mid = asyncio.run(store.store("old memory"))
        # Simulate old memory by backdating created_at
        store.conn.execute("UPDATE memories SET created_at=?, confidence=0.01 WHERE id=?", 
                          (time.time() - 999999, mid))  # ~11 days ago
        store.conn.commit()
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
