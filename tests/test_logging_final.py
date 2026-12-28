import sys, os, pytest
sys.path.insert(0, "src")
class TestLoggingFinal:
    def test_logging_levels_dict(self):
        from fangbridge.utils.logging import LEVELS
        assert isinstance(LEVELS, dict)
        assert "INFO" in LEVELS
        assert "ERROR" in LEVELS
    
    def test_logging_info_doesnt_crash(self):
        from fangbridge.utils.logging import info, debug, error
        info("test info message")
        debug("test debug message")
        error("test error message")
        assert True
    
    def test_logging_current_level(self):
        from fangbridge.utils.logging import _current_level
        assert isinstance(_current_level, int)
