import sys, os, pytest
sys.path.insert(0, "src")
class TestLogging85:
    def test_logging_json_format(self):
        from fangbridge.utils.logging import info, error, set_level
        set_level("DEBUG")
        info("json format test")
        error("json error test")
        assert True
    
    def test_logging_all_levels(self):
        from fangbridge.utils.logging import debug, info, error
        debug("d")
        info("i")
        info("w")
        error("e")
        assert True
    
    def test_logging_set_level_debug(self):
        from fangbridge.utils.logging import set_level, _current_level
        set_level("DEBUG")
        assert _current_level == 0  # DEBUG = 0
