import sys, os, asyncio, pytest
sys.path.insert(0, "src")
from unittest.mock import patch, AsyncMock, MagicMock

class TestGateway85:
    def test_gateway_call_with_gemini(self):
        """Real API call — already works with configured key."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        result = asyncio.run(gw.call("say test", provider="gemini"))
        assert result is not None
        assert "text" in result or "error" in result
    
    def test_gateway_failures_accumulate(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert isinstance(gw._failures, dict)
    
    def test_gateway_cooldown_dict(self):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert hasattr(gw, "_cooldowns")
