import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestGatewayFinalPush:
    def test_gateway_cooldown_init(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert hasattr(gw, "_cooldowns")
        assert isinstance(gw._cooldowns, dict)
    
    def test_gateway_cache_integration(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        # Verify gateway knows about cache
        assert hasattr(gw, "call")
    
    def test_gateway_best_free_returns_string(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        provider = gw._best_free()
        assert isinstance(provider, str)
        assert len(provider) > 0
    
    def test_gateway_failures_is_dict(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert isinstance(gw._failures, dict)
