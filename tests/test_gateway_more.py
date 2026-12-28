import sys, os, pytest
sys.path.insert(0, "src")
class TestGatewayMore:
    def test_gateway_failures_dict(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert isinstance(gw._failures, dict)
    
    def test_gateway_best_free_valid(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        provider = gw._best_free()
        assert provider in ("gemini", "deepseek", "phi4", "auto")
    
    def test_gateway_cooldowns(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert isinstance(gw._cooldowns, dict)
