import sys, os, pytest, importlib
sys.path.insert(0, "src")
class TestConfigLoaderFull:
    def test_cache_defaults(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("cache.ttl_hours") == 24
        assert cfg.get("cache.max_entries") == 1000
    
    def test_compaction_defaults(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("compaction.keep_last") == 3
        assert cfg.get("compaction.max_summary_tokens") == 200
    
    def test_sync_defaults(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("sync.mode") == "file"
    
    def test_debug_defaults(self):
        from fangbridge.utils.config_loader import cfg
        assert cfg.get("debug.enabled") in (True, False)
        assert cfg.get("debug.trace_mcp_calls") == False
    
    def test_singleton(self):
        from fangbridge.utils.config_loader import get_config, cfg
        c2 = get_config()
        assert c2 is cfg
