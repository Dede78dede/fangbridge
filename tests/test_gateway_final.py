"""Gateway final coverage push."""
import sys, os, pytest, asyncio
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.gateway import LLMGateway

class TestGatewayFinal:
    def test_provider_structure(self):
        gw = LLMGateway()
        for p in gw.PROVIDERS:
            assert "name" in p
            assert "free" in p
            assert "quota" in p
            assert "url" in p
    
    def test_free_providers_count(self):
        gw = LLMGateway()
        free = [p for p in gw.PROVIDERS if p["free"]]
        assert len(free) >= 2
    
    def test_paid_fallback_exists(self):
        gw = LLMGateway()
        paid = [p for p in gw.PROVIDERS if not p["free"]]
        assert len(paid) >= 1
