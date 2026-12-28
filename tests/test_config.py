"""Config tests."""
import sys, os, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.config import get_config, get

class TestConfig:
    def test_get_config_returns_dict(self):
        cfg = get_config()
        assert isinstance(cfg, dict)
    
    def test_get_returns_string(self):
        val = get("FB_LOG_LEVEL", "INFO")
        assert isinstance(val, str)
    
    def test_keys_exist(self):
        cfg = get_config()
        for key in ["FB_LOG_LEVEL", "FB_POOL_MAX", "FB_AUTONOMY_CAP"]:
            assert key in cfg

class TestConfigValues:
    def test_log_level_valid(self):
        val = get("FB_LOG_LEVEL", "INFO")
        assert val in ["DEBUG", "INFO", "WARNING", "ERROR"]
    
    def test_autonomy_cap_is_numeric(self):
        from fangbridge.utils.config import get_int
        val = get_int("FB_AUTONOMY_CAP", 50)
        assert val > 0

    # === PRECISE TESTS (kill mutation survivors) ===
    def test_ram_min_positive(self):
        """Kill >->< at L64: validate() ram_min_configured must be True."""
        from fangbridge.utils.config import validate
        result = validate()
        assert result["ram_min_configured"] is True


    def test_ram_min_configured_positive(self):
        """L64: ram_min > 0 check should return True for default 200."""
        from fangbridge.utils.config import get_int
        val = get_int('FB_RAM_MIN_MB', 200)
        assert val > 0  # Default 200 > 0
