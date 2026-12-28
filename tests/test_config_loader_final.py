import sys, os, pytest, importlib
sys.path.insert(0, "src")
class TestConfigLoaderFinal:
    def test_cfg_get_with_default(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("nonexistent.key", 42) == 42
        assert cfg.get("nonexistent.key") is None
    
    def test_cfg_all_returns_dict(self):
        from fangbridge.utils.config_loader import cfg
        all_cfg = cfg.all()
        assert isinstance(all_cfg, dict)
        assert len(all_cfg) >= 10
    
    def test_cfg_singleton(self):
        from fangbridge.utils.config_loader import get_config
        c1 = get_config()
        c2 = get_config()
        assert c1 is c2
    
    def test_env_override_bool(self):
        os.environ["FB_DEBUG__ENABLED"] = "true"
        import fangbridge.utils.config_loader as cl
        importlib.reload(cl)
        assert cl.cfg.get("debug.enabled") == True
        del os.environ["FB_DEBUG__ENABLED"]
