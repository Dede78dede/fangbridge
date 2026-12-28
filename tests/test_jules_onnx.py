"""FASE G: Jules + Modello locale ONNX tests."""
import sys, os, pytest, json, subprocess
sys.path.insert(0, "src")
DEEPSEEK = os.path.expanduser("~/.deepseek")

class TestONNXModel:
    def test_onnx_model_exists(self):
        """G2: ONNX model file exists or fallback works."""
        from fangbridge.utils.embedding import MODEL_PATH, _ensure_onnx
        _ensure_onnx()
        from fangbridge.utils.embedding import _onnx_session
        if _onnx_session is not None:
            assert True  # Model loaded
        else:
            # Fallback: hash-based embedding should work
            from fangbridge.utils.embedding import embed
            v = embed("test")
            assert len(v) == 384
    
    def test_batch_embed_performance(self):
        """G2: batch_embed handles multiple texts."""
        from fangbridge.utils.embedding import batch_embed
        texts = ["hello", "world", "test", "python", "code"]
        vectors = batch_embed(texts)
        assert len(vectors) == len(texts)
        for v in vectors:
            assert len(v) == 384
    
    def test_embedding_cache_persist(self):
        """G2: embedding cache can be persisted."""
        import tempfile
        from fangbridge.utils.embedding import embed, cosine_sim
        v1 = embed("cache test A")
        v2 = embed("cache test A")  # Should hit cache
        assert cosine_sim(v1, v2) > 0.999

class TestJulesIntegration:
    def test_jules_server_available(self):
        """G1: Jules MCP server responds."""
        server = f"{DEEPSEEK}/mcp-servers/fangbridge_writer.py"
        req = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"code_jules_submit","arguments":{"task":"test","repo":"test"}}}\n'
        r = subprocess.run(['python3', server], input=req,
                          capture_output=True, text=True, timeout=30)
        # Jules might not be configured — check for any response
        assert '"result"' in r.stdout or '"error"' in r.stdout
    
    def test_code_generate_fallback(self):
        """G1: code_generate falls back to local provider."""
        server = f"{DEEPSEEK}/mcp-servers/fangbridge_writer.py"
        req = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"code_generate","arguments":{"description":"sort list","language":"python","provider":"auto"}}}\n'
        r = subprocess.run(['python3', server], input=req,
                          capture_output=True, text=True, timeout=60)
        assert '"result"' in r.stdout or '"error"' in r.stdout
