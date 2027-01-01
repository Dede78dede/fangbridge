"""V7.3.0 Sprint 1 — offline tests for gateway auto-fallback."""
import asyncio


class TestGatewayFallback:
    def test_fallback_order_exists(self):
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        assert hasattr(gateway, "FALLBACK_ORDER")
        assert len(gateway.FALLBACK_ORDER) >= 3
        assert "gemini" in gateway.FALLBACK_ORDER

    def test_try_providers_method(self):
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        assert callable(gateway._try_providers)
        assert asyncio.iscoroutinefunction(gateway._try_providers)

    def test_call_with_fallback_uses_stubbed_provider_sequence(self, monkeypatch):
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        monkeypatch.setattr(gateway, "_best_free", lambda: "gemini")
        calls = []

        async def offline_call(prompt, provider="auto"):
            calls.append((prompt, provider))
            if provider == "deepseek":
                return {"text": "OK", "provider": provider}
            return {"error": "offline stubbed failure", "provider": provider}

        monkeypatch.setattr(gateway, "call", offline_call)
        result = asyncio.run(gateway.call_with_fallback("say OK"))

        assert result == {"text": "OK", "provider": "deepseek"}
        assert [provider for _, provider in calls] == ["gemini", "gemini", "deepseek"]
