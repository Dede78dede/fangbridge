import sys, os, pytest, asyncio
sys.path.insert(0, "src")

class TestGatewayMock:
    def test_gateway_has_providers(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert gw._best_free() in ("gemini", "deepseek", "auto")
    
    def test_gateway_call_exists(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert callable(gw.call)
        assert asyncio.iscoroutinefunction(gw.call)
    
    def test_gateway_env_providers(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert gw._best_free() is not None
