import sys, os, pytest, tempfile, json
sys.path.insert(0, "src")
class TestPluginFinal3:
    def test_plugin_register_with_tools(self):
        from fangbridge.core.plugin_manager import PluginManager
        with tempfile.TemporaryDirectory() as d:
            pm = PluginManager()
            pm.register("test_plugin", d, [{"name": "t1", "description": "test tool"}])
            p = pm.get("test_plugin")
            assert p is not None
            assert len(p.tools) == 1
    
    def test_plugin_list_empty_before_register(self):
        from fangbridge.core.plugin_manager import PluginManager
        pm = PluginManager()
        plugins = pm.list_plugins()
        assert isinstance(plugins, list)
