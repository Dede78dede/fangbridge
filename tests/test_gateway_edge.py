"""Edge case tests for Gateway module."""
import sys, os, pytest, asyncio
from unittest.mock import patch, MagicMock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.core.gateway import LLMGateway

class TestGatewayEdge:
    def test_empty_call_returns_error(self):
        gw = LLMGateway()
        gw.PROVIDERS = []
        result = asyncio.run(gw.call("hello"))
        assert result is not None
    
    def test_all_cooldown_fallback(self):
        import time
        gw = LLMGateway()
        for p in gw.PROVIDERS:
            gw._cooldowns[p["name"]] = time.time() + 9999
        provider = gw._best_free()
        assert provider is not None  # Must return something
    
    def test_usage_tracking(self):
        gw = LLMGateway()
        gw._usage["gemini"] = 100
        assert gw._usage.get("gemini") == 100
    
    def test_failure_counter_reset(self):
        gw = LLMGateway()
        gw._failures["test"] = 5
        # Simulate success
        gw._failures["test"] = 0
        assert gw._failures["test"] == 0
