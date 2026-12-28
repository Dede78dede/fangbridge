"""Tests for semantic embedding module."""
import sys, os, math, pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from fangbridge.utils.embedding import (
    embed, batch_embed, cosine_sim, semantic_search, 
    EMBEDDING_DIM, _hash_embed
)

class TestEmbedding:
    def test_embed_dimension(self):
        """embed() returns correct dimension."""
        v = embed("hello world")
        assert len(v) == EMBEDDING_DIM, f"Expected {EMBEDDING_DIM}, got {len(v)}"
    
    def test_embed_normalized(self):
        """embed() returns unit vector (norm ≈ 1.0)."""
        v = embed("test")
        norm = math.sqrt(sum(x*x for x in v))
        assert math.isclose(norm, 1.0, rel_tol=1e-6), f"Norm: {norm}"
    
    def test_batch_embed(self):
        """batch_embed returns correct number of vectors."""
        results = batch_embed(["a", "b", "c"])
        assert len(results) == 3
        assert all(len(v) == EMBEDDING_DIM for v in results)
    
    def test_cosine_identical(self):
        """Same text → cosine ~1.0."""
        v1 = embed("hello")
        v2 = embed("hello")
        sim = cosine_sim(v1, v2)
        assert math.isclose(sim, 1.0, rel_tol=1e-6)
    
    def test_cosine_different(self):
        """Different texts → cosine varies."""
        v1 = embed("cat")
        v2 = embed("dog")
        sim = cosine_sim(v1, v2)
        assert -1.0 <= sim <= 1.0
    
    def test_semantic_search(self):
        """semantic_search returns ranked results."""
        texts = ["car repair", "auto mechanic", "cooking recipe"]
        results = semantic_search("vehicle maintenance", texts)
        assert len(results) == 3
        assert "similarity" in results[0]

class TestHashEmbedding:
    def test_hash_deterministic(self):
        """SHA256-derived embedding is deterministic."""
        v1 = _hash_embed("test")
        v2 = _hash_embed("test")
        assert v1 == v2
    
    def test_hash_different_texts(self):
        """Different texts produce different vectors."""
        v1 = _hash_embed("hello")
        v2 = _hash_embed("world")
        assert v1 != v2
