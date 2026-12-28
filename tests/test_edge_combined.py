"""Combined edge case tests."""
import sys, os, json, asyncio, math, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestCombinedEdge:
    def test_embedding_zero_length_vector(self):
        from fangbridge.utils.embedding import embed, EMBEDDING_DIM
        v = embed("")
        assert len(v) == EMBEDDING_DIM
    
    def test_mcp_unknown_method(self):
        from fangbridge.protocols.mcp_adapter import MCPAdapter
        a = MCPAdapter("test", {})
        r = asyncio.run(a.handle({"jsonrpc":"2.0","id":1,"method":"invalid.method"}))
        assert "error" in r
    
    def test_gateway_provider_init(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert len(gw.PROVIDERS) >= 3
