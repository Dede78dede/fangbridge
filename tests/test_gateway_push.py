import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestGatewayPush:
    def test_gateway_init_state(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert hasattr(gw, "_cooldowns")
        assert hasattr(gw, "_failures")
        assert hasattr(gw, "_best_free")
    
    def test_gateway_call_with_provider(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        result = asyncio.run(gw.call("say OK", provider="gemini"))
        assert result is not None
        assert "text" in result or "error" in result
    
    def test_gateway_best_free_not_none(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert gw._best_free() is not None
