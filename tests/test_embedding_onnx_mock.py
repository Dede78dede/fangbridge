"""Mock ONNX session tests for embedding coverage."""
import sys, os, pytest
from unittest.mock import patch, MagicMock
import numpy as np
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestEmbeddingONNXMock:
    def test_onnx_embed_with_mock_session(self):
        """_onnx_embed works with mocked ONNX session."""
        from fangbridge.utils import embedding
        
        # Mock the ONNX session
        mock_session = MagicMock()
        mock_output = np.random.randn(1, 128, 384).astype(np.float32)
        mock_session.run.return_value = [mock_output]
        
        embedding._onnx_session = mock_session
        try:
            result = embedding._onnx_embed("test text")
            assert len(result) == embedding.EMBEDDING_DIM
        finally:
            embedding._onnx_session = None
    
    def test_download_model_function(self):
        """download_model is callable."""
        from fangbridge.utils.embedding import download_model
        assert callable(download_model)
    
    def test_batch_embed_various_sizes(self):
        """batch_embed handles various input sizes."""
        from fangbridge.utils.embedding import batch_embed
        for texts in [[], ["a"], ["a", "b", "c", "d", "e"]]:
            results = batch_embed(texts)
            assert len(results) == len(texts)
    
    def test_cosine_similarity_extremes(self):
        """Cosine of identical=1.0, orthogonal via text."""
        from fangbridge.utils.embedding import embed, cosine_sim
        v1 = embed("hello")
        v2 = embed("hello")
        assert abs(cosine_sim(v1, v2) - 1.0) < 1e-6
    
    def test_semantic_search_top_k(self):
        """Semantic search respects top_k."""
        from fangbridge.utils.embedding import semantic_search
        texts = [f"item {i}" for i in range(100)]
        results = semantic_search("query", texts, top_k=5)
        assert len(results) <= 5
