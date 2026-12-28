"""V7.3.0 Sprint 1 — Test: Gateway auto-fallback."""
import sys, os, asyncio, pytest
sys.path.insert(0, "src")

class TestGatewayFallback:
    def test_fallback_order_exists(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert hasattr(gw, 'FALLBACK_ORDER')
        assert len(gw.FALLBACK_ORDER) >= 3
        assert 'gemini' in gw.FALLBACK_ORDER
    
    def test_try_providers_method(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert callable(gw._try_providers)
        assert asyncio.iscoroutinefunction(gw._try_providers)
    
    def test_call_with_fallback(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert callable(gw.call_with_fallback)
        result = asyncio.run(gw.call_with_fallback("say OK"))
        assert result is not None
        assert "text" in result or "error" in result
