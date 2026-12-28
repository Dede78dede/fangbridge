import sys, os, pytest
sys.path.insert(0, "src")
class TestEmbedding85:
    def test_embedding_embed(self):
        from fangbridge.utils.embedding import embed
        result = embed("hello world")
        assert isinstance(result, (list, tuple))
        assert len(result) > 0
    
    def test_embedding_cosine_sim(self):
        from fangbridge.utils.embedding import cosine_sim
        v1 = [1.0, 0.0]
        v2 = [1.0, 0.0]
        sim = cosine_sim(v1, v2)
        assert abs(sim - 1.0) < 0.01
    
    def test_embedding_batch(self):
        from fangbridge.utils.embedding import batch_embed
        results = batch_embed(["hello", "world"])
        assert isinstance(results, (list, tuple))
        assert len(results) >= 1
    
    def test_embedding_model_path(self):
        from fangbridge.utils.embedding import MODEL_PATH, EMBEDDING_DIM
        assert isinstance(EMBEDDING_DIM, int)
        assert EMBEDDING_DIM > 0
