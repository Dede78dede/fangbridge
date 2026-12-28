import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestTUI85:
    def test_tui_status(self):
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        s = asyncio.run(tui.status())
        assert "version" in s
    
    def test_tui_health(self):
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        h = asyncio.run(tui.health())
        assert "ram_free_mb" in h or "ram" in str(h).lower()
    
    def test_tui_quick_health(self):
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        h = asyncio.run(tui.quick_health())
        assert isinstance(h, (dict, str, bool))
    
    def test_tui_modules(self):
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        mods = asyncio.run(tui.list_modules())
        assert isinstance(mods, (list, dict))
        assert len(mods) >= 1
    
    def test_tui_module_status(self):
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        ms = asyncio.run(tui.module_status("fangbridge"))
        assert isinstance(ms, (dict, list))
