import sys, os, pytest
sys.path.insert(0, "src")
class TestTextualTUI85:
    def test_textual_tui_import(self):
        from fangbridge.cli.textual_tui import FangBridgeTUI
        assert FangBridgeTUI is not None
    
    def test_textual_tui_smoke(self):
        """Just verify the module compiles and has expected classes."""
        import fangbridge.cli.textual_tui as tt
        assert hasattr(tt, 'FangBridgeTUI')
        assert hasattr(tt, 'DashboardWidget')
        assert hasattr(tt, 'ChatWidget')
        assert hasattr(tt, 'MemoryWidget')
        assert hasattr(tt, 'DebateWidget')
    
    def test_textual_tui_bindings(self):
        from fangbridge.cli.textual_tui import FangBridgeTUI
        assert len(FangBridgeTUI.BINDINGS) >= 4
