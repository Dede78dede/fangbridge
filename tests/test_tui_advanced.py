"""Advanced TUI tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.cli.tui import TUIBridge

class TestTUIAdvanced:
    def test_status_fields(self):
        tui = TUIBridge()
        status = asyncio.run(tui.status())
        for field in ["version", "modules_loaded", "uptime", "mcp_protocol", "endpoints"]:
            assert field in status, f"Missing field: {field}"
    
    def test_health_returns_dict(self):
        tui = TUIBridge()
        health = asyncio.run(tui.health())
        assert isinstance(health, dict)
        assert "status" in health
    
    def test_list_modules_complete(self):
        tui = TUIBridge()
        modules = asyncio.run(tui.list_modules())
        assert len(modules) >= 12
        expected = ["core/memory", "core/gateway", "core/router", "core/session",
                    "agents/code_intel", "agents/system_ops", "agents/autonomy"]
        for mod in expected:
            assert mod in modules
