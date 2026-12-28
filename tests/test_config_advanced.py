"""Advanced config tests."""
import sys, os, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.config import get_config, get, get_int

class TestConfigAdvanced:
    def test_get_int_returns_int(self):
        val = get_int("FB_POOL_MAX", 8)
        assert isinstance(val, int)
    def test_get_int_default(self):
        val = get_int("NONEXISTENT", 42)
        assert val == 42
    def test_get_default(self):
        val = get("NONEXISTENT", "fallback")
        assert val == "fallback"
    def test_config_cached(self):
        c1 = get_config()
        c2 = get_config()
        assert c1 is c2
