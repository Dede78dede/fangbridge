import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestGatewayFinal3:
    def test_gateway_init_cooldowns(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert gw._cooldowns == {}
    
    def test_gateway_init_failures(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert gw._failures == {}
    
    def test_gateway_fallback_order(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert len(gw.FALLBACK_ORDER) >= 4
        assert gw.FALLBACK_ORDER[0] == "gemini"
