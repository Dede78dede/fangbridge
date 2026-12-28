import sys, os, pytest, tempfile
sys.path.insert(0, "src")
class TestPlugin85:
    def test_plugin_register_and_get(self):
        from fangbridge.core.plugin_manager import PluginManager
        with tempfile.TemporaryDirectory() as d:
            pm = PluginManager()
            pm.register("test_plugin", d, [{"name": "tool1"}])
            plugin = pm.get("test_plugin")
            assert plugin is not None
    
    def test_plugin_get_nonexistent(self):
        from fangbridge.core.plugin_manager import PluginManager
        pm = PluginManager()
        plugin = pm.get("nonexistent_plugin_xyz")
        assert plugin is None
    
    def test_plugin_list_with_plugins(self):
        from fangbridge.core.plugin_manager import PluginManager
        with tempfile.TemporaryDirectory() as d:
            pm = PluginManager()
            pm.register("p1", d, [{"name": "t1"}, {"name": "t2"}])
            plugins = pm.list_plugins()
            assert isinstance(plugins, list)
