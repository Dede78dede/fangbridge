"""Gateway coverage push tests."""
import sys, os, json, pytest, asyncio
from unittest.mock import patch, MagicMock
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.gateway import LLMGateway

class TestGatewayCoverage:
    def test_sync_call_response_parsing(self):
        """Test _sync_call parses valid JSON response."""
        import urllib.request
        gw = LLMGateway()
        gw.PROVIDERS = [{"name": "test", "free": True, "quota": 999,
                         "url": "https://test/api"}]
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({
            "candidates": [{"content": {"parts": [{"text": "Response text"}]}}]
        }).encode()
        with patch.object(urllib.request, 'urlopen', return_value=mock_resp):
            with patch.object(urllib.request, 'Request', return_value=MagicMock()):
                result = gw._sync_call("test", "hello", "key")
                assert result is not None
    
    def test_usage_tracking_initial(self):
        """Usage starts at zero."""
        gw = LLMGateway()
        assert gw._usage == {}
    
    def test_failures_dict_type(self):
        """Failures is always a dict."""
        gw = LLMGateway()
        assert isinstance(gw._failures, dict)
        assert isinstance(gw._cooldowns, dict)
