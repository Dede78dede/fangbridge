import sys, os, pytest, json, tempfile
sys.path.insert(0, "src")
class TestPluginManagerFinal2:
    def test_plugin_get_nonexistent(self):
        from fangbridge.core.plugin_manager import PluginManager
        pm = PluginManager()
        assert pm.get("nonexistent") is None
    
    def test_plugin_register_multiple(self):
        from fangbridge.core.plugin_manager import PluginManager
        with tempfile.TemporaryDirectory() as d:
            pm = PluginManager()
            pm.register("p1", d, [{"name": "t1"}, {"name": "t2"}])
            pm.register("p2", d, [{"name": "t3"}])
            plugins = pm.list_plugins()
            assert len(plugins) >= 2
    
    def test_plugin_import_works(self):
        import fangbridge.core.plugin_manager
        assert hasattr(fangbridge.core.plugin_manager, 'PluginManager')
