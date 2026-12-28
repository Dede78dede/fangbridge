import sys, os, pytest
sys.path.insert(0, "src")
class TestConfigLoaderFinal3:
    def test_cfg_memory_tiers(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("memory_tiers.l1_extract_every") == 5
        assert cfg.get("memory_tiers.l2_summarize_every") == 20
    
    def test_cfg_compaction(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("compaction.keep_last") == 3
    
    def test_cfg_webui_port(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("webui.port") in (8080, 9090, None)  # env may override
