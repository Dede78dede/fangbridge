import sys, os, pytest
sys.path.insert(0, "src")
class TestConfigLoaderFinal2:
    def test_cfg_get_all_keys(self):
        from fangbridge.utils.config_loader import cfg
        all_cfg = cfg.all()
        assert len(all_cfg) >= 15
    
    def test_cfg_get_nonexistent(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("nonexistent.deep.key", 42) == 42
    
    def test_cfg_singleton(self):
        from fangbridge.utils.config_loader import get_config, cfg
        c1 = get_config()
        c2 = get_config()
        assert c1 is c2
