"""Embedding final coverage push."""
import sys, os, math, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.embedding import (
    embed, batch_embed, cosine_sim, semantic_search,
    EMBEDDING_DIM, _hash_embed, _onnx_embed, _onnx_session
)

class TestEmbeddingFinal:
    def test_hash_embed_deterministic(self):
        v1 = _hash_embed("hello")
        v2 = _hash_embed("hello")
        assert v1 == v2
    
    def test_hash_embed_different(self):
        v1 = _hash_embed("cat")
        v2 = _hash_embed("dog")
        assert v1 != v2
    
    def test_hash_embed_normalized(self):
        v = _hash_embed("test")
        norm = math.sqrt(sum(x*x for x in v))
        assert math.isclose(norm, 1.0, rel_tol=1e-6)
    
    def test_hash_embed_length_varies(self):
        v1 = _hash_embed("short")
        v2 = _hash_embed("very long text " * 100)
        assert len(v1) == len(v2) == EMBEDDING_DIM

    def test_cosine_identical_is_one(self):
        v = embed("test")
        sim = cosine_sim(v, v)
        assert math.isclose(sim, 1.0, rel_tol=1e-9)
    
    def test_semantic_search_empty_query(self):
        results = semantic_search("", ["a", "b", "c"])
        assert len(results) == 3
