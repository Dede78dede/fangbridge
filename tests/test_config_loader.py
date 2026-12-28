import sys, os, pytest
sys.path.insert(0, "src")
class TestConfigLoader:
    def test_config_defaults(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("webui.port") == 8080
        assert cfg.get("cache.threshold") == 0.92
    
    def test_config_env_override(self):
        os.environ["FB_WEBUI__PORT"] = "9999"
        import importlib, fangbridge.utils.config_loader as cl
        importlib.reload(cl)
        assert cl.cfg.get("webui.port") == 9999
        del os.environ["FB_WEBUI__PORT"]
    
    def test_config_all(self):
        from fangbridge.utils.config_loader import cfg
        all_cfg = cfg.all()
        assert "webui.port" in all_cfg
        assert len(all_cfg) > 10
