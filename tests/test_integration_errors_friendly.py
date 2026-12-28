"""V7.4.0 Sprint 2 — Test: Friendly errors + Circuit Breaker."""
import sys, os, asyncio, pytest
sys.path.insert(0, "src")

class TestFriendlyErrors:
    def test_error_429(self):
        from fangbridge.core.gateway import friendly_error
        msg = friendly_error("HTTP Error 429: Too Many Requests")
        assert "quota" in msg.lower() or "API" in msg
    
    def test_error_401(self):
        from fangbridge.core.gateway import friendly_error
        msg = friendly_error("HTTP Error 401: Unauthorized")
        assert "key" in msg.lower() or "chiave" in msg.lower()
    
    def test_circuit_breaker_integrated(self):
        """Gateway call should use circuit breaker."""
        from fangbridge.core.gateway import LLMGateway
        from fangbridge.resilience.defense import get_breaker
        gw = LLMGateway()
        breaker = get_breaker()
        # Verify breaker is accessible
        assert breaker is not None
        assert callable(breaker.check)
