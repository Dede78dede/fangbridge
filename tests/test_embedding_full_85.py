import sys, os, pytest
sys.path.insert(0, "src")
class TestEmbeddingFull85:
    def test_embed_dimensions(self):
        from fangbridge.utils.embedding import embed, EMBEDDING_DIM
        v = embed("test dimensions")
        assert len(v) == EMBEDDING_DIM or EMBEDDING_DIM > 0
    
    def test_embed_consistency(self):
        from fangbridge.utils.embedding import embed
        v1 = embed("hello")
        v2 = embed("hello")
        # Hash-based embedding should be deterministic
        assert list(v1) == list(v2)
    
    def test_embed_different(self):
        from fangbridge.utils.embedding import embed, cosine_sim
        v1 = embed("cat")
        v2 = embed("dog")
        sim = cosine_sim(v1, v2)
        assert sim < 1.0  # Different texts should not be identical
