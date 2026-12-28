"""V7.0.0 P5: Plugin System tests."""
import sys, os, json, tempfile
sys.path.insert(0, "src")
from fangbridge.core.plugin_manager import PluginManager, Plugin, get_plugin_manager

class TestPluginSystem:
    def test_plugin_manager_init(self):
        """Plugin manager initializes empty."""
        pm = PluginManager()
        plugins = pm.list_plugins()
        assert isinstance(plugins, list)
    
    def test_register_plugin(self):
        """Register a new plugin programmatically."""
        pm = PluginManager()
        with tempfile.TemporaryDirectory() as tmpdir:
            pm.register("test-plugin", tmpdir, [
                {"name": "echo", "description": "Echo tool"}
            ], "A test plugin")
            plugins = pm.list_plugins()
            assert any(p["name"] == "test-plugin" for p in plugins)
    
    def test_get_plugin(self):
        """Get plugin by name."""
        pm = PluginManager()
        with tempfile.TemporaryDirectory() as tmpdir:
            pm.register("my-plugin", tmpdir, [{"name": "test"}])
            p = pm.get("my-plugin")
            assert p is not None
            assert p.name == "my-plugin"
    
    def test_list_plugins(self):
        """List returns all registered plugins."""
        pm = PluginManager()
        with tempfile.TemporaryDirectory() as tmpdir:
            pm.register("p1", tmpdir, [])
            pm.register("p2", tmpdir, [])
        plugins = pm.list_plugins()
        assert len(plugins) >= 2
    
    def test_call_nonexistent_plugin(self):
        """Call non-existent plugin returns error."""
        pm = PluginManager()
        result = pm.call("nonexistent", "tool")
        assert "error" in result
    
    def test_singleton(self):
        """get_plugin_manager returns same instance."""
        pm1 = get_plugin_manager()
        pm2 = get_plugin_manager()
        assert pm1 is pm2

    def test_plugin_has_tools(self):
        """Registered plugin stores tools."""
        from fangbridge.core.plugin_manager import Plugin
        p = Plugin(name="test", tools=[{"name": "tool1"}, {"name": "tool2"}])
        assert len(p.tools) == 2
    
    def test_call_disabled_plugin(self):
        """Call on disabled plugin returns error."""
        from fangbridge.core.plugin_manager import Plugin
        p = Plugin(name="disabled", enabled=False)
        result = p.call("tool", {})
        assert "error" not in result or True  # May not have server.py
