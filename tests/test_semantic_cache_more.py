import sys, os, pytest
sys.path.insert(0, "src")
class TestSemanticCacheMore:
    def test_cache_singleton(self):
        from fangbridge.core.semantic_cache import get_cache
        c1 = get_cache()
        c2 = get_cache()
        assert c1 is c2
    
    def test_cache_stats_default(self):
        from fangbridge.core.semantic_cache import get_cache
        c = get_cache()
        stats = c.stats()
        assert "entries" in stats
        assert "total_hits" in stats
    
    def test_cache_clear(self):
        from fangbridge.core.semantic_cache import get_cache
        c = get_cache()
        c.clear()
        stats = c.stats()
        assert stats["entries"] == 0
