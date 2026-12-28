"""V7.3.0 Sprint 1 T6 — Test: Demo plugins auto-discovered."""
import sys, os, json, pytest
sys.path.insert(0, "src")

class TestPluginDemo:
    def test_plugins_exist(self):
        plugins_dir = os.path.expanduser("~/.deepseek/plugins")
        dirs = [d for d in os.listdir(plugins_dir) if os.path.isdir(os.path.join(plugins_dir, d))]
        assert len(dirs) >= 2
    
    def test_manifest_valid(self):
        plugins_dir = os.path.expanduser("~/.deepseek/plugins")
        for d in os.listdir(plugins_dir):
            mf = os.path.join(plugins_dir, d, "manifest.json")
            if os.path.exists(mf):
                with open(mf) as f:
                    m = json.load(f)
                assert "name" in m
                assert "tools" in m
                assert len(m["tools"]) >= 1
    
    def test_plugin_manager_discovers(self):
        from fangbridge.core.plugin_manager import PluginManager
        import fangbridge.core.plugin_manager as pm
        # Point to real plugins dir
        old = pm.PLUGIN_DIR
        pm.PLUGIN_DIR = os.path.expanduser("~/.deepseek/plugins")
        try:
            pm2 = PluginManager()
            plugins = pm2.list_plugins()
            assert len(plugins) >= 2
        finally:
            pm.PLUGIN_DIR = old
