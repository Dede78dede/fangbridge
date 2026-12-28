"""Import-based tests for async MemoryStore — with real coverage."""
import sys, os, pytest, asyncio, time

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.memory import MemoryStore, get_memory

@pytest.fixture
def store():
    """Create a MemoryStore with temp in-memory DB."""
    import sqlite3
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
    ms._lock = __import__('threading').Lock()
    return ms

class TestAsyncMemoryStore:
    def test_store_returns_id(self, store):
        mid = asyncio.run(store.store("hello world"))
        assert mid is not None
        assert len(mid) == 16
    
    def test_search_returns_list(self, store):
        asyncio.run(store.store("pytest search test"))
        results = asyncio.run(store.search("pytest"))
        assert isinstance(results, list)
        assert len(results) > 0
    
    def test_empty_search(self, store):
        results = asyncio.run(store.search("xyznonexistent999"))
        assert isinstance(results, list)
    
    def test_consolidate(self, store):
        result = asyncio.run(store.consolidate())
        assert "hippocampal_to_neocortical" in result
    
    def test_decay(self, store):
        result = asyncio.run(store.decay())
        assert "decayed" in result
    
    
    def test_multiple_stores(self, store):
        """Store multiple items and search."""
        import asyncio
        ids = []
        for i in range(5):
            mid = asyncio.run(store.store(f"test item {i}"))
            ids.append(mid)
        assert len(ids) == 5
        results = asyncio.run(store.search("test item"))
        assert len(results) >= 5
    
    def test_decay_no_old_memories(self, store):
        """Decay with fresh memories should decay none."""
        import asyncio
        asyncio.run(store.store("fresh memory"))
        result = asyncio.run(store.decay(tau=999999.0))
        assert result["decayed"] == 0  # All too fresh
    
    def test_consolidate_below_threshold(self, store):
        """Memories with access_count < 3 should not consolidate."""
        import asyncio
        asyncio.run(store.store("low access memory", confidence=0.5, collection="test"))
        result = asyncio.run(store.consolidate())
        assert result["hippocampal_to_neocortical"] == 0

    def test_singleton(self):
        mem1 = get_memory()
        mem2 = get_memory()
        assert mem1 is mem2  # Same instance
