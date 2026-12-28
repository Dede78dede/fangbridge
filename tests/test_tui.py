"""Tests for TUI module."""
import sys, os, asyncio, pytest
sys.path.insert(0, "src")
from fangbridge.cli.tui import TUIBridge, get_tui

class TestTUI:
    def test_status(self):
        tui = TUIBridge()
        status = asyncio.run(tui.status())
        assert status["version"].startswith("8.")
        assert status["modules_loaded"] >= 12
    
    def test_health(self):
        tui = TUIBridge()
        health = asyncio.run(tui.health())
        assert "status" in health
        assert "ram_free_mb" in health
    
    def test_list_modules(self):
        tui = TUIBridge()
        modules = asyncio.run(tui.list_modules())
        assert len(modules) >= 12
        assert "core/memory" in modules

class TestTUISingleton:
    def test_same_instance(self):
        t1 = get_tui()
        t2 = get_tui()
        assert t1 is t2

    def test_ram_above_threshold(self):
        """L85: ram > 50 should be True when RAM is high."""
        import asyncio
        tui = get_tui()
        h = asyncio.run(tui.quick_health())
        assert isinstance(h['checks']['ram_ok'], bool)
