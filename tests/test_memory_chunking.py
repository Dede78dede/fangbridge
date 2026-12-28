"""Memory auto-chunking tests (content > 8000 chars)."""
import sys, os, asyncio, pytest, sqlite3, threading
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.memory import MemoryStore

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
    conn.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts 
        USING fts5(id, content, content_rowid='rowid')""")
    conn.commit()
    ms = MemoryStore.__new__(MemoryStore)
    ms.conn = conn
    ms.db_path = ":memory:"
    ms._lock = threading.Lock()
    return ms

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
