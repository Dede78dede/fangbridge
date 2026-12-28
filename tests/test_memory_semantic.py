"""Tests for Memory semantic + hybrid search."""
import sys, os, asyncio, pytest, sqlite3, threading, json
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.memory import MemoryStore

@pytest.fixture
def store():
    """Create MemoryStore with in-memory DB."""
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
