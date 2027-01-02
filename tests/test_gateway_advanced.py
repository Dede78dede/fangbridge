"""Advanced tests for Gateway module."""
import sys, os, json, pytest, asyncio
from unittest.mock import patch, MagicMock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.core.gateway import LLMGateway, get_gateway

class TestGatewayAdvanced:
    def test_async_call_error_path(self, monkeypatch, tmp_path):
        """Async call handles missing API key gracefully."""
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.delenv("TEST_API_KEY", raising=False)
        gw = LLMGateway()
        gw.PROVIDERS = [{"name": "test", "free": True, "quota": 999, "url": "http://test"}]

        def unexpected_provider_call(*args, **kwargs):
            raise AssertionError("missing-key path must not call the provider")

        monkeypatch.setattr(gw, "_sync_call", unexpected_provider_call)
        result = asyncio.run(gw.call("hello", provider="test"))
        assert result == {"error": "No API key for test"}
    
    def test_concurrent_failures(self):
        """Multiple failures increment counter correctly."""
        import urllib.request, urllib.error
        gw = LLMGateway()
        gw.PROVIDERS = [{"name": "test", "free": True, "quota": 999, "url": "http://test"}]
        for _ in range(5):
            with patch.object(urllib.request, 'urlopen', side_effect=urllib.error.URLError("x")):
                gw._sync_call("test", "hello", "key")
        assert gw._failures.get("test", 0) == 5
    
    def test_singleton_preserves_state(self):
        """get_gateway returns same instance with preserved state."""
        gw1 = get_gateway()
        gw1._usage["test"] = 42
        gw2 = get_gateway()
        assert gw2._usage.get("test") == 42
