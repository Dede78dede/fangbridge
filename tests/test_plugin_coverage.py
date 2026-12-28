
import sys, os, pytest, tempfile, json
sys.path.insert(0, "src")
class TestPluginCoverage:
    def test_plugin_register_with_json(self):
        from fangbridge.core.plugin_manager import PluginManager
        with tempfile.TemporaryDirectory() as d:
            pm = PluginManager()
            pm.register("test1", d, [{"name": "t1"}, {"name": "t2"}])
            assert pm.get("test1") is not None
    
    def test_plugin_list_empty(self):
        from fangbridge.core.plugin_manager import PluginManager
        import fangbridge.core.plugin_manager as pmod
        old = pmod.PLUGIN_DIR
        pmod.PLUGIN_DIR = "/tmp/nonexistent_plugins"
        try:
            pm = PluginManager()
            assert isinstance(pm.list_plugins(), list)
        finally:
            pmod.PLUGIN_DIR = old
    
    def test_plugin_singleton(self):
        from fangbridge.core.plugin_manager import get_plugin_manager
        p1 = get_plugin_manager()
        p2 = get_plugin_manager()
        assert p1 is p2
