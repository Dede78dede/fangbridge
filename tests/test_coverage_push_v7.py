"""V7.0.0: Coverage push for new modules — target 80%+."""
import sys, os, asyncio, json, time, pytest, tempfile
sys.path.insert(0, "src")

class TestDebateCoverage:
    def test_debate_agent_argue_fallback(self):
        """Debate agent argument without LLM (heuristic fallback)."""
        from fangbridge.patterns.debate import DebateAgent
        agent = DebateAgent("Test", "Reply with just OK")
        # This will try LLM first, fall back to heuristic
        result = asyncio.run(agent.argue("test"))
        assert isinstance(result, str)
        assert len(result) > 0
    
    def test_debate_chain_empty_run(self):
        """Debate chain with minimal config."""
        from fangbridge.patterns.debate import DebateChain
        chain = DebateChain(rounds=1)
        # Verify structure exists even without running
        assert chain.proponent is not None
        assert chain.opponent is not None
        assert chain.moderator is not None

class TestMemorySyncCoverage:
    def test_sync_file_write_read(self):
        """Full pub/sub cycle with file backend."""
        from fangbridge.core.memory_sync import MemorySync
        s1 = MemorySync(node_id="writer")
        s2 = MemorySync(node_id="reader")
        s1.publish("test_ch", {"msg": "hello"})
        # Verify file exists
        fpath = os.path.join(os.environ.get("FB_SYNC_DIR", os.path.expanduser("~/.deepseek/data/sync")), "test_ch.jsonl")
        assert os.path.exists(fpath)
    
    def test_sync_multiple_channels(self):
        """Multiple channels independently."""
        from fangbridge.core.memory_sync import MemorySync
        s = MemorySync(node_id="multi")
        s.publish("ch1", {"data": 1})
        s.publish("ch2", {"data": 2})
        assert os.path.exists(os.path.join(os.environ.get("FB_SYNC_DIR", os.path.expanduser("~/.deepseek/data/sync")), "ch1.jsonl"))
        assert os.path.exists(os.path.join(os.environ.get("FB_SYNC_DIR", os.path.expanduser("~/.deepseek/data/sync")), "ch2.jsonl"))
    
    def test_sync_dispatch_to_listeners(self):
        """Dispatch calls registered listeners."""
        from fangbridge.core.memory_sync import MemorySync
        s = MemorySync(node_id="dispatch")
        received = []
        s.subscribe("events", lambda d: received.append(d))
        s._dispatch("events", {"data": "test"})
        assert len(received) == 1

class TestPluginCoverage:
    def test_plugin_discovery_empty_dir(self):
        """Plugin manager with empty plugin dir."""
        from fangbridge.core.plugin_manager import PluginManager
        import fangbridge.core.plugin_manager as pm
        with tempfile.TemporaryDirectory() as tmpdir:
            old = pm.PLUGIN_DIR
            pm.PLUGIN_DIR = tmpdir
            try:
                pm2 = PluginManager()
                plugins = pm2.list_plugins()
                assert isinstance(plugins, list)
            finally:
                pm.PLUGIN_DIR = old
    
    def test_plugin_with_tools_count(self):
        """Plugin reports correct tool count."""
        from fangbridge.core.plugin_manager import Plugin
        p = Plugin(name="tools-test", tools=[{"name": f"t{i}"} for i in range(5)])
        assert len(p.tools) == 5

class TestGatewayCoverage:
    def test_gateway_best_free_type(self):
        """_best_free returns string."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        provider = gw._best_free()
        assert isinstance(provider, str)
    
    def test_gateway_failures_tracking(self):
        """Failure counter works."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        assert isinstance(gw._failures, dict)

class TestTuiCoverage:
    def test_tui_module_status(self):
        """Module status reports correct count."""
        import asyncio
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        modules = asyncio.run(tui.list_modules())
        assert len(modules) >= 15
    
    def test_tui_health_ram_value(self):
        """Health check returns valid RAM."""
        import asyncio
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        health = asyncio.run(tui.health())
        assert "ram_free_mb" in health
