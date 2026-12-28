import sys, os, pytest
sys.path.insert(0, "src")
class TestSemanticCacheFinal2:
    def test_cache_get_miss(self):
        from fangbridge.core.semantic_cache import get_cache
        c = get_cache()
        result = c.get("nonexistent query for cache test")
        assert result is None
    
    def test_cache_stats_entries(self):
        from fangbridge.core.semantic_cache import get_cache
        c = get_cache()
        stats = c.stats()
        assert "entries" in stats
        assert stats["entries"] >= 0
    
    def test_cache_set_and_get(self):
        from fangbridge.core.semantic_cache import get_cache
        c = get_cache()
        c.set("test_key_final2", "test_value_final2")
        assert c.get("test_key_final2") == "test_value_final2"
    
    def test_cache_threshold(self):
        from fangbridge.core.semantic_cache import get_cache
        c = get_cache()
        assert hasattr(c, 'threshold')
