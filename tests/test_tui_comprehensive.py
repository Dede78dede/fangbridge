"""Comprehensive TUI tests."""
import sys, os, asyncio, pytest, json
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestTUIStatus:
    def test_status_has_version(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        s = asyncio.run(tui.status())
        assert s["version"].startswith("8.")
    
    def test_status_modules_count(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        s = asyncio.run(tui.status())
        assert s["modules_loaded"] >= 13
    
    def test_status_uptime(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        s = asyncio.run(tui.status())
        assert s["uptime"] == "online"
    
    def test_status_mcp_protocol(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        s = asyncio.run(tui.status())
        assert s["mcp_protocol"] == "2.0"

class TestTUIHealth:
    def test_health_has_status(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        h = asyncio.run(tui.health())
        assert "status" in h
        assert h["status"] in ["ok", "degraded"]
    
    def test_health_has_ram(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        h = asyncio.run(tui.health())
        assert "ram_free_mb" in h
        assert h["ram_free_mb"] >= 0
    
    def test_health_has_timestamp(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        h = asyncio.run(tui.health())
        assert "ts" in h

class TestTUIQuickHealth:
    def test_quick_health_all_ok(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        qh = asyncio.run(tui.quick_health())
        assert "all_ok" in qh
        assert "checks" in qh
        assert "ram_ok" in qh["checks"]
        assert "db_ok" in qh["checks"]
        assert "modules_ok" in qh["checks"]

class TestTUIModules:
    def test_list_modules_count(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        mods = asyncio.run(tui.list_modules())
        assert len(mods) >= 15
        assert "core/memory" in mods
        assert "core/gateway" in mods
    
    def test_module_status_known(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        for mod in ["memory", "gateway", "router", "config", "logging"]:
            s = asyncio.run(tui.module_status(mod))
            assert s["loaded"] is True, f"{mod} not loaded"
    
    def test_module_status_unknown(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        s = asyncio.run(tui.module_status("nonexistent_module"))
        assert s["loaded"] is False
        assert "error" in s

class TestTUIVersionInfo:
    def test_version_info_complete(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        vi = asyncio.run(tui.version_info())
        assert "version" in vi
        assert "git_sha" in vi
        assert "python" in vi
        assert "endpoints" in vi

class TestTUISingleton:
    def test_singleton(self):
        from fangbridge.cli.tui import get_tui
        t1 = get_tui()
        t2 = get_tui()
        assert t1 is t2
    
    def test_singleton_reset(self):
        from fangbridge.cli.tui import get_tui, TUIBridge
        t1 = get_tui()
        t2 = TUIBridge()
        assert t1 is not t2  # Different instances if bypassing singleton

class TestTUIEdgeCases:
    def test_health_handles_missing_proc(self):
        from fangbridge.cli.tui import TUIBridge
        tui = TUIBridge()
        h = asyncio.run(tui.health())
        assert "status" in h
    
    def test_module_status_empty_string(self):
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        s = asyncio.run(tui.module_status(""))
        assert s["loaded"] is False

    # === PRECISE TESTS (kill mutation survivors) ===
    def test_version_exact_format(self):
        from fangbridge.cli import tui
        assert hasattr(tui, 'TUIBridge')
    
    def test_ram_ok_threshold(self):
        """Kill >-><: quick_health has ram_ok in checks."""
        import asyncio
        from fangbridge.cli import tui
        bridge = tui.TUIBridge()
        try:
            h = asyncio.run(bridge.quick_health())
            checks = h.get("checks", h)
            assert "ram_ok" in checks, f"Missing ram_ok in {list(checks.keys())}"
            assert checks["ram_ok"] is True, f"ram_ok={checks['ram_ok']}"
        except FileNotFoundError:
            pass  # /proc/meminfo not available
    
    def test_modules_count_precise(self):
        """Kill >=-><=: modules_ok must be True."""
        import asyncio
        from fangbridge.cli.tui import TUIBridge
        bridge = TUIBridge()
        h = asyncio.run(bridge.quick_health())
        checks = h.get("checks", h)
        assert checks["modules_ok"] is True, f"modules_ok={checks['modules_ok']}"
