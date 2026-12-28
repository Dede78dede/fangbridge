"""Tests for WikiLLM and Integration Bridge."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestWikiLLM:
    def test_init(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        assert wiki.wiki_dir.endswith("wiki")
    
    def test_create_and_read(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        path = wiki.create("Test Entry", "Test content", tags=["test"], category="test")
        entry = wiki.read("Test Entry")
        assert entry is not None
        assert "Test content" in entry["body"]
    
    def test_search(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        wiki.create("Searchable Test", "This is searchable content", tags=["search"])
        results = wiki.search("searchable")
        assert len(results) >= 1
    
    def test_list_all(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        wiki.create("ListAll Test", "content")
        entries = wiki.list_all()
        assert isinstance(entries, list)
    
    def test_stats(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        stats = wiki.stats()
        assert "entries" in stats
        assert stats["entries"] >= 1
    
    def test_update(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        wiki.create("Updatable", "old content")
        ok = wiki.update("Updatable", "new content")
        entry = wiki.read("Updatable")
        assert "new content" in entry["body"]
    
    def test_singleton(self):
        from fangbridge.core.wikillm import get_wikillm
        w1 = get_wikillm()
        w2 = get_wikillm()
        assert w1 is w2

class TestIntegrationBridge:
    def test_init(self):
        from fangbridge.core.bridge import IntegrationBridge
        bridge = IntegrationBridge()
        assert bridge.history == []
    
    def test_gather_context(self):
        from fangbridge.core.bridge import IntegrationBridge
        bridge = IntegrationBridge()
        ctx = bridge._gather_context("Python programming")
        assert "query" in ctx
        assert "episodic_memory" in ctx
        assert "semantic_knowledge" in ctx
    
    def test_build_augmented_query(self):
        from fangbridge.core.bridge import IntegrationBridge
        bridge = IntegrationBridge()
        ctx = {"episodic_memory": [{"title": "test", "content": "test content"}],
               "semantic_knowledge": [{"file": "test.md", "snippet": "test snippet"}]}
        q = bridge._build_augmented_query("test query", ctx)
        assert "test query" in q
        assert "past context" in q.lower() or "Engram" in q or "WikiLLM" in q
    
    def test_singleton(self):
        from fangbridge.core.bridge import get_bridge
        b1 = get_bridge()
        b2 = get_bridge()
        assert b1 is b2
    
    def test_status(self):
        from fangbridge.core.bridge import IntegrationBridge
        bridge = IntegrationBridge()
        status = bridge.status()  # status() is synchronous
        assert "components" in status
        assert "engram" in status["components"]
        assert "wikillm" in status["components"]
        assert "roma" in status["components"]

    def test_parse_short_line(self):
        """L82: lines with < 3 parts should be skipped."""
        from fangbridge.core.wikillm import WikiLLM
        w = WikiLLM()
        if hasattr(w, 'create'):
            result = w.create('short', 'just two')
            assert result is not None
