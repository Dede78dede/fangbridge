import sys, os, pytest
sys.path.insert(0, "src")
class TestConfig85:
    def test_config_get(self):
        from fangbridge.utils.config import get, get_config
        val = get("FB_TEST_VAR", "default_val")
        assert val == "default_val"
    
    def test_config_get_int(self):
        from fangbridge.utils.config import get_int, get_config
        val = get_int("FB_RAM_MIN_MB", 200)
        assert isinstance(val, int)
        assert val >= 0
    
    def test_config_validate(self):
        from fangbridge.utils.config import validate, get_config
        result = validate()
        assert isinstance(result, (bool, dict, type(None)))
    
    def test_config_prefix(self):
        from fangbridge.utils.config import ENV_PREFIX
        assert ENV_PREFIX == "FB_"
