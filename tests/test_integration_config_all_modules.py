"""V7.3.0 Sprint 1 T7 — Test: Config loaded by all modules."""
import sys, os, pytest
sys.path.insert(0, "src")

class TestConfigAllModules:
    def test_webui_uses_config(self):
        from fangbridge.webui.server import app
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("webui.port") == 8080
    
    def test_cache_uses_config(self):
        from fangbridge.utils.config_loader import cfg
        from fangbridge.core.semantic_cache import get_cache
        c = get_cache()
        stats = c.stats()
        assert "entries" in stats
        # Config loaded
        assert cfg.get("cache.threshold") > 0

    def test_memory_tiers_config(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("memory_tiers.l1_extract_every") == 5
        assert cfg.get("memory_tiers.l2_summarize_every") == 20
