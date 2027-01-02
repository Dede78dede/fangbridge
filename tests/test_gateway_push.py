"""Gateway state and offline dispatch tests."""
import asyncio


class TestGatewayPush:
    def test_gateway_init_state(self):
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        assert hasattr(gateway, "_cooldowns")
        assert hasattr(gateway, "_failures")
        assert callable(gateway._best_free)

    def test_gateway_call_with_provider_uses_offline_stub(self, monkeypatch):
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        monkeypatch.setenv("GEMINI_API_KEY", "offline-test-key")

        def offline_sync_call(provider, prompt, api_key):
            assert api_key == "offline-test-key"
            return {"text": "OK", "provider": provider}

        monkeypatch.setattr(gateway, "_sync_call", offline_sync_call)
        result = asyncio.run(gateway.call("say OK offline", provider="gemini"))
        assert result == {"text": "OK", "provider": "gemini"}

    def test_gateway_best_free_not_none(self):
        from fangbridge.core.gateway import LLMGateway

        gateway = LLMGateway()
        assert gateway._best_free() in {provider["name"] for provider in gateway.PROVIDERS}
