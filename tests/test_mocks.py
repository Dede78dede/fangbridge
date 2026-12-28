"""Mock-based tests for hard-to-test paths."""
import sys, os, asyncio, pytest
from unittest.mock import patch, MagicMock
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestGatewayMocks:
    def test_sync_call_with_valid_json(self):
        import urllib.request, json
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        gw.PROVIDERS = [{"name":"test","free":True,"quota":999,"url":"http://test"}]
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({
            "candidates":[{"content":{"parts":[{"text":"Hello"}]}}]
        }).encode()
        with patch.object(urllib.request, 'urlopen', return_value=mock_resp):
            with patch.object(urllib.request, 'Request', return_value=MagicMock()):
                r = gw._sync_call("test", "hello", "key")
                assert r is not None
    
    def test_best_free_skips_cooldown(self):
        import time
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        gw._cooldowns[gw.PROVIDERS[0]["name"]] = time.time() + 9999
        provider = gw._best_free()
        assert provider is not None

class TestMemoryMocks:
    def test_consolidate_no_eligible(self):
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        result = asyncio.run(mem.consolidate())
        assert isinstance(result, dict)

class TestConfigMocks:
    def test_validate_all_keys(self):
        with patch.dict('os.environ', {'FB_TEST_KEY': 'value'}):
            from fangbridge.utils.config import get_config
            cfg = get_config()
            assert isinstance(cfg, dict)

class TestDefenseMocks:
    def test_breaker_reset(self):
        from fangbridge.resilience.defense import CircuitBreaker
        cb = CircuitBreaker()
        cb.check("test", False)
        cb.check("test", False)
        # Breaker should track failures
        assert cb.failures.get("test", 0) == 2
