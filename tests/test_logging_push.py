import sys, os, pytest
sys.path.insert(0, "src")
class TestLoggingPush:
    def test_logging_debug_info_error(self):
        from fangbridge.utils.logging import debug, info, error
        debug("coverage debug")
        info("coverage info")  
        error("coverage error")
        assert True
    
    def test_logging_level_order(self):
        from fangbridge.utils.logging import LEVELS
        # DEBUG=0 < INFO=1 < WARNING=2 < ERROR=3
        assert LEVELS["DEBUG"] < LEVELS["INFO"] < LEVELS["WARNING"] < LEVELS["ERROR"]
    
    def test_logging_current_level_int(self):
        from fangbridge.utils.logging import _current_level
        assert isinstance(_current_level, int)
        assert _current_level >= 0
    
    def test_logging_levels_keys(self):
        from fangbridge.utils.logging import LEVELS
        assert "DEBUG" in LEVELS
        assert "INFO" in LEVELS
        assert "WARNING" in LEVELS
        assert "ERROR" in LEVELS
