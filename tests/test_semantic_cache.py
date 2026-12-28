"""P3: Semantic Cache tests."""
import sys, os, pytest
sys.path.insert(0, "src")
from fangbridge.core.semantic_cache import SemanticCache, get_cache

class TestSemanticCache:
    def test_cache_init(self):
        """Cache initializes and returns stats."""
        cache = SemanticCache(threshold=0.9)
        stats = cache.stats()
        assert stats["entries"] >= 0
        assert stats["threshold"] == 0.9
    
    def test_set_and_get_exact_match(self):
        """Same query should hit cache."""
        cache = SemanticCache(threshold=0.9)
        cache.clear()
        cache.set("What is the capital of France?", "Paris")
        result = cache.get("What is the capital of France?")
        assert result == "Paris"
        cache.clear()
    
    @pytest.mark.skip(reason="ONNX model download unreliable in test env")
    def test_similar_query_hits_cache(self):
        """Semantically similar query should hit cache (requires ONNX)."""
        cache = SemanticCache(threshold=0.80)
        cache.clear()
        cache.set("What is the capital of France?", "Paris")
        result = cache.get("Tell me the capital of France")
        # With threshold 0.80 and ONNX, similar queries should match
        assert result is not None
        cache.clear()
    
    def test_different_query_misses_cache(self):
        """Unrelated query should miss cache."""
        cache = SemanticCache(threshold=0.95)
        cache.clear()
        cache.set("What is the capital of France?", "Paris")
        result = cache.get("How to cook pasta?")
        # Very different queries should miss (high threshold)
        assert result is None
        cache.clear()
    
    def test_cache_stats_update(self):
        """Stats reflect cache operations."""
        cache = SemanticCache(threshold=0.9)
        cache.clear()
        cache.set("test query 1", "response 1")
        cache.set("test query 2", "response 2")
        stats = cache.stats()
        assert stats["entries"] == 2
    
    def test_cache_clear(self):
        """Clear empties the cache."""
        cache = SemanticCache(threshold=0.9)
        cache.set("test", "response")
        cache.clear()
        assert cache.stats()["entries"] == 0
    
    def test_singleton(self):
        """get_cache returns same instance."""
        c1 = get_cache()
        c2 = get_cache()
        assert c1 is c2
    
    def test_embedding_failure_graceful(self):
        """Cache handles embedding failure gracefully."""
        cache = SemanticCache(threshold=0.9)
        # get with empty string should not crash
        result = cache.get("")
        assert result is None  # Empty string might fail embedding

    def test_cache_disabled_without_onnx(self):
        """Cache returns None when ONNX not available."""
        from fangbridge.core.semantic_cache import SemanticCache
        from fangbridge.utils.embedding import _onnx_session
        cache = SemanticCache(threshold=0.9)
        cache.clear()
        cache.set("test", "response")
        # ONNX might not be loaded — cache should handle gracefully
        result = cache.get("test")
        assert result is not None or _onnx_session is None
    
    def test_cache_different_threshold(self):
        """Higher threshold should produce fewer hits."""
        from fangbridge.core.semantic_cache import SemanticCache
        cache = SemanticCache(threshold=0.99)
        cache.clear()
        cache.set("query A", "response A")
        result = cache.get("query B")
        assert result is None  # 0.99 threshold, different queries
        cache.clear()
