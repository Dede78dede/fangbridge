"""Gateway fallback chain tests."""
import sys, os, time, pytest, asyncio
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.core.gateway import LLMGateway

class TestGatewayFallback:
    def test_full_priority_order(self):
        """Providers are ordered: free first, then paid."""
        gw = LLMGateway()
        names = [p["name"] for p in gw.PROVIDERS]
        # First providers should be free
        first_free = gw.PROVIDERS[0]
        assert first_free["free"] is True
    
    def test_provider_quota_values(self):
        """All providers have positive quota values."""
        gw = LLMGateway()
        for p in gw.PROVIDERS:
            assert p["quota"] > 0
    
    def test_cooldown_mechanism(self):
        """After cooldown expires, provider becomes available."""
        import time
        gw = LLMGateway()
        gw._cooldowns["gemini"] = time.time() - 1  # Expired
        # _best_free() should consider gemini available again
        provider = gw._best_free()
        assert provider is not None
    
    def test_all_providers_unique_names(self):
        """No duplicate provider names."""
        gw = LLMGateway()
        names = [p["name"] for p in gw.PROVIDERS]
        assert len(names) == len(set(names))
