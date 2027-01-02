"""Import-based tests for LLM Gateway — with mock HTTP."""
import sys, os, json, pytest
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "src"))

class TestGatewayRouting:
    def test_best_free_returns_free_provider(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        gw._cooldowns = {}
        provider = gw._best_free()
        assert provider in ["gemini", "nvidia"]
    
    def test_best_free_fallback_to_paid(self):
        from fangbridge.core.gateway import LLMGateway
        import time
        gw = LLMGateway()
        for p in gw.PROVIDERS:
            if p.get("free"):
                gw._cooldowns[p["name"]] = time.time() + 9999
        provider = gw._best_free()
        assert provider == "deepseek"
    
    def test_providers_have_required_fields(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        for p in gw.PROVIDERS:
            assert "name" in p
            assert "free" in p
            assert "quota" in p
            assert isinstance(p["free"], bool)

class TestGatewayCall:
    def test_sync_call_handles_error(self):
        from fangbridge.core.gateway import LLMGateway
        import urllib.request, urllib.error
        gw = LLMGateway()
        gw.PROVIDERS = [{"name": "gemini", "free": True, "quota": 500,
                         "url": "https://example.com/api"}]
        with patch.object(urllib.request, 'urlopen', side_effect=urllib.error.URLError("timeout")):
            result = gw._sync_call("gemini", "hello", "fake-key")
            assert result is not None
            assert "error" in result
            assert gw._failures.get("gemini", 0) == 1


class TestCircuitBreaker:
    def test_breaker_closed_initial(self):
        """Circuit breaker starts with empty state."""
        from fangbridge.resilience.defense import get_breaker
        cb = get_breaker()
        assert isinstance(cb.failures, dict)
        assert isinstance(cb.cooldowns, dict)
    
    def test_breaker_opens_after_failures(self):
        """Breaker opens after MAX_FAILURES."""
        from fangbridge.resilience.defense import get_breaker
        import time
        cb = get_breaker()
        # Simulate 3 failures
        for _ in range(3):
            cb.check("test_provider", False)
        assert cb.failures.get("test_provider", 0) >= 3
        assert "test_provider" in cb.cooldowns
    
    def test_breaker_resets_on_success(self):
        """Breaker resets failure count on success."""
        from fangbridge.resilience.defense import get_breaker
        cb = get_breaker()
        cb.check("test2", False)
        cb.check("test2", False)
        cb.check("test2", True)  # Success resets
        assert cb.failures.get("test2", 0) == 0

class TestEnsembleRouting:
    def test_gateway_provider_list(self):
        """Gateway has all required providers."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        names = [p["name"] for p in gw.PROVIDERS]
        assert "gemini" in names
        assert "deepseek" in names
        assert any(p["free"] for p in gw.PROVIDERS)
    
    def test_gateway_free_providers_exist(self):
        """At least one free provider is available."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        free = [p for p in gw.PROVIDERS if p["free"]]
        assert len(free) >= 1, "No free providers configured"



class TestAsyncCallPath:
    def test_async_call_mock(self, monkeypatch, tmp_path):
        """Async call() routes through _sync_call via thread pool."""
        from fangbridge.core.gateway import LLMGateway
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.setenv("TEST_API_KEY", "offline-test-key")
        gw = LLMGateway()
        # Set a known free provider
        gw.PROVIDERS = [{"name": "test", "free": True, "quota": 999, "url": "http://test"}]

        def offline_sync_call(provider, prompt, api_key):
            assert provider == "test"
            assert prompt == "hello"
            assert api_key == "offline-test-key"
            return {"error": "offline test response", "provider": provider}

        monkeypatch.setattr(gw, "_sync_call", offline_sync_call)
        import asyncio
        result = asyncio.run(gw.call("hello", provider="test"))
        assert result == {"error": "offline test response", "provider": "test"}
    
    def test_best_free_skips_cooldown(self):
        """_best_free skips providers on cooldown."""
        from fangbridge.core.gateway import LLMGateway
        import time
        gw = LLMGateway()
        # Put gemini on cooldown
        gw._cooldowns["gemini"] = time.time() + 9999
        provider = gw._best_free()
        # Should skip gemini and return nvidia
        assert provider != "gemini"


class TestGatewayEdgeCases:
    def test_empty_providers_handled(self):
        """Gateway handles empty provider list."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        orig = gw.PROVIDERS
        gw.PROVIDERS = []
        try:
            result = gw._best_free()
            assert result is not None  # Should return something
        finally:
            gw.PROVIDERS = orig
    
    def test_all_providers_on_cooldown(self):
        """When all free providers on cooldown, falls back to paid."""
        from fangbridge.core.gateway import LLMGateway
        import time
        gw = LLMGateway()
        for p in gw.PROVIDERS:
            gw._cooldowns[p["name"]] = time.time() + 9999
        provider = gw._best_free()
        assert provider is not None  # Should still return a provider


class TestProviderURLs:
    def test_all_providers_have_urls(self):
        """Every provider has a valid URL."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        for p in gw.PROVIDERS:
            assert "url" in p, f"Missing URL for {p['name']}"
            assert p["url"].startswith("http"), f"Bad URL for {p['name']}: {p['url']}"
    
    def test_provider_count(self):
        """Gateway has at least 3 providers."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert len(gw.PROVIDERS) >= 3
    
    def test_free_vs_paid_ratio(self):
        """More free providers than paid."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        free = [p for p in gw.PROVIDERS if p.get("free")]
        paid = [p for p in gw.PROVIDERS if not p.get("free")]
        assert len(free) >= len(paid), "Should have at least as many free as paid"


class TestGatewayState:
    def test_initial_state(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert gw._failures == {}
        assert gw._cooldowns == {}
    
    
    def test_multiple_error_increments(self):
        """Failures increment correctly across calls."""
        from fangbridge.core.gateway import LLMGateway
        import urllib.request, urllib.error
        gw = LLMGateway()
        gw.PROVIDERS = [{"name": "gemini", "free": True, "quota": 500,
                         "url": "https://example.com/api"}]
        for _ in range(3):
            with patch.object(urllib.request, 'urlopen', side_effect=urllib.error.URLError("x")):
                gw._sync_call("gemini", "hello", "key")
        assert gw._failures.get("gemini", 0) == 3

    def test_singleton(self):
        from fangbridge.core.gateway import get_gateway
        gw1 = get_gateway()
        gw2 = get_gateway()
        assert gw1 is gw2
