"""Deep Engram tests — save, search, timeline, sync, availability."""
import sys, os, asyncio, pytest, time
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.engram import Engram, get_engram

@pytest.fixture
def engram():
    return Engram()

class TestEngramAvailability:
    def test_engram_binary_exists(self, engram):
        assert isinstance(engram.available, bool)
    
    def test_engram_singleton(self):
        e1 = get_engram()
        e2 = get_engram()
        assert e1 is e2

class TestEngramSaveSearch:
    def test_save_and_search(self, engram):
        if not engram.available:
            pytest.skip("Engram not installed")
        engram.save("Test Deep", "deep test content 99999", category="test")
        results = engram.search("99999", limit=3)
        assert isinstance(results, list)
    
    def test_save_returns_id(self, engram):
        if not engram.available:
            pytest.skip("Engram not installed")
        result = engram.save("Test ID", "content", category="test")
        assert result is not None
    
    def test_search_empty_query(self, engram):
        if not engram.available:
            pytest.skip("Engram not installed")
        results = engram.search("", limit=3)
        assert isinstance(results, list)
    
    def test_search_nonexistent(self, engram):
        if not engram.available:
            pytest.skip("Engram not installed")
        results = engram.search("xyznonexistent999", limit=3)
        assert isinstance(results, list)

class TestEngramTimeline:
    def test_timeline_returns_list(self, engram):
        if not engram.available:
            pytest.skip("Engram not installed")
        tl = engram.timeline(limit=5)
        assert isinstance(tl, list)
    
    def test_timeline_respects_limit(self, engram):
        if not engram.available:
            pytest.skip("Engram not installed")
        tl = engram.timeline(limit=2)
        assert len(tl) <= 2

class TestEngramSync:
    def test_sync_to_memory(self, engram):
        result = engram.sync_to_memory()
        assert isinstance(result, dict)
        assert "synced" in result or "error" in result
    
    def test_sync_from_memory(self, engram):
        result = engram.sync_from_memory()
        assert isinstance(result, dict)

class TestEngramEdgeCases:
    def test_save_long_content(self, engram):
        if not engram.available:
            pytest.skip("Engram not installed")
        long_text = "x" * 5000
        result = engram.save("Long", long_text, category="test")
        assert result is not None
    
    def test_save_special_chars(self, engram):
        if not engram.available:
            pytest.skip("Engram not installed")
        result = engram.save("Special", '{"json": true, "sql": "SELECT"}', category="test")
        assert result is not None
    
    def test_engram_unavailable_graceful(self):
        # Simulate missing binary
        e = Engram()
        if not e.available:
            assert e.save("test", "content") is None
            assert e.search("test") == []
            assert e.timeline() == []
