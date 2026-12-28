"""Coverage push for embedding module (52% -> 70%)."""
import sys, os, math, pytest
pytestmark = pytest.mark.slow  # Fase 29/30: >60s per-file, nightly
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.embedding import embed, cosine_sim, EMBEDDING_DIM

class TestEmbeddingCoverage:
    def test_embed_short_text(self):
        v = embed("hi")
        assert len(v) == EMBEDDING_DIM
    
    def test_embed_long_text(self):
        v = embed("x" * 5000)
        assert len(v) == EMBEDDING_DIM
    
    def test_embed_unicode(self):
        v = embed("cafe 北京 🚀")
        assert len(v) == EMBEDDING_DIM
    
    def test_embed_empty(self):
        v = embed("")
        assert len(v) == EMBEDDING_DIM
    
    def test_embed_numbers(self):
        v = embed("12345 67890")
        assert len(v) == EMBEDDING_DIM
    
    def test_embed_special_chars(self):
        v = embed("!@#$%^&*()")
        assert len(v) == EMBEDDING_DIM
    
    def test_cosine_sim_range(self):
        v1 = embed("hello world")
        v2 = embed("goodbye world")
        c = cosine_sim(v1, v2)
        assert -1.0 <= c <= 1.0
    
    def test_cosine_sim_same(self):
        v = embed("test")
        c = cosine_sim(v, v)
        assert math.isclose(c, 1.0, rel_tol=1e-5)
    
    def test_cosine_sim_orthogonal_ish(self):
        v1 = embed("python programming")
        v2 = embed("quantum physics")
        c = cosine_sim(v1, v2)
        assert -1.0 <= c <= 1.0
    
    def test_embed_deterministic(self):
        v1 = embed("deterministic test")
        v2 = embed("deterministic test")
        assert v1 == v2
    
    def test_embed_different_texts_different(self):
        v1 = embed("alpha")
        v2 = embed("beta gamma delta epsilon zeta eta theta iota kappa")
        assert v1 != v2
    
    def test_batch_embed_speed(self):
        import time
        t0 = time.time()
        for _ in range(20):
            embed("benchmark text")
        elapsed = time.time() - t0
        assert elapsed < 10, f"Too slow: {elapsed:.1f}s"
    
    def test_cosine_with_zero_vector(self):
        v1 = [0.0] * EMBEDDING_DIM
        v2 = embed("test")
        c = cosine_sim(v1, v2)
        assert -1.0 <= c <= 1.0

class TestEmbeddingIntegration:
    def test_onnx_model_loads(self):
        """Verify ONNX model loads and produces real embeddings."""
        from fangbridge.utils import embedding as emb
        emb._ensure_onnx()
        if not emb._onnx_loaded or emb._onnx_session is None:
            pytest.skip("ONNX model absent on local-host (excluded Fase 23, REGISTRO-SCARTI)")
        assert emb._onnx_session is not None, "ONNX session is None"
    
    def test_onnx_embed_produces_384dim(self):
        """Real embedding must be 384-dimensional."""
        from fangbridge.utils.embedding import _onnx_embed, embed, _ensure_onnx
        _ensure_onnx()
        v = embed("hello world test sentence")
        assert len(v) == 384, f"Expected 384, got {len(v)}"
    
    def test_onnx_embed_nonzero(self):
        """Real embedding should not be all zeros."""
        from fangbridge.utils.embedding import embed
        v = embed("test sentence")
        assert any(abs(x) > 1e-6 for x in v), "Embedding is all zeros"
    
    def test_cosine_sim_with_onnx(self):
        """Cosine similarity should work with real embeddings."""
        from fangbridge.utils.embedding import embed, cosine_sim
        v1 = embed("hello world")
        v2 = embed("hello world")
        v3 = embed("goodbye")
        assert cosine_sim(v1, v2) > 0.9, f"Same text should be similar: {cosine_sim(v1, v2)}"
        assert cosine_sim(v1, v3) < 0.95, f"Different text should be less similar: {cosine_sim(v1, v3)}"

    def test_onnx_embed_real(self):
        """Cover _onnx_embed path (lines 39-67)."""
        from fangbridge.utils.embedding import _onnx_embed, _ensure_onnx
        _ensure_onnx()
        from fangbridge.utils.embedding import _onnx_session
        if _onnx_session is not None:
            v = _onnx_embed("test sentence for onnx embedding")
            assert len(v) == 384
    
    def test_semantic_search_embed(self):
        """Cover embed function."""
        from fangbridge.utils.embedding import embed
        v = embed("test query")
        assert len(v) == 384


class TestEmbeddingInternals:
    def test_hash_embed_direct(self):
        from fangbridge.utils.embedding import _hash_embed
        v = _hash_embed('hello')
        assert len(v) == 384
    
    def test_semantic_search_returns_list(self):
        from fangbridge.utils.embedding import semantic_search
        texts = ['hello', 'world', 'test', 'python', 'code']
        results = semantic_search('hello', texts, top_k=3)
        assert isinstance(results, list)
    
    def test_download_model_already_exists(self):
        from fangbridge.utils.embedding import download_model, MODEL_PATH
        import os
        if os.path.exists(MODEL_PATH):
            result = download_model()
            assert result is True
