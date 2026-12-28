import sys, os, pytest, importlib
sys.path.insert(0, "src")
class TestConfigLoader85:
    def test_cfg_cache_settings(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("cache.ttl_hours") == 24
        assert cfg.get("cache.max_entries") == 1000
    
    def test_cfg_sync_settings(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("sync.interval_sec") == 5
    
    def test_cfg_compaction_settings(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("compaction.keep_last") == 3
