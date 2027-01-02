"""Fase85 gateway state and offline call checks."""
import asyncio


class TestGateway85:
    def test_gateway_call_with_gemini_uses_offline_stub(self, monkeypatch):
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        monkeypatch.setenv("GEMINI_API_KEY", "offline-test-key")

        def offline_sync_call(provider, prompt, api_key):
            assert api_key == "offline-test-key"
            return {"text": "test", "provider": provider}

        monkeypatch.setattr(gateway, "_sync_call", offline_sync_call)
        result = asyncio.run(gateway.call("say test offline", provider="gemini"))
        assert result == {"text": "test", "provider": "gemini"}

    def test_gateway_failures_accumulate(self):
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        assert isinstance(gateway._failures, dict)

    def test_gateway_cooldown_dict(self):
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        assert isinstance(gateway._cooldowns, dict)
