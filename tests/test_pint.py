"""Tests for pint unit-aware thresholds."""
import sys, os, pytest

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.pint_units import (
    RAM_SURVIVAL, RAM_ECONOMY, RAM_BALANCED,
    DISK_WARN, DISK_CRITICAL, CACHE_TTL, LOG_ROTATION,
    check_ram_threshold, get_thresholds, ureg
)

class TestPintThresholds:
    def test_ram_units(self):
        """RAM thresholds use correct units."""
        assert str(RAM_SURVIVAL.units) == "megabyte"  # pint unit check
        assert RAM_SURVIVAL.magnitude == 400
        assert RAM_ECONOMY.magnitude == 800
    
    def test_disk_units(self):
        """Disk thresholds in GB."""
        assert DISK_WARN.to("MB").magnitude == 1000.0
        assert DISK_CRITICAL.to("MB").magnitude == 500.0
    
    def test_time_units(self):
        """Cache TTL in seconds."""
        assert CACHE_TTL.to("minute").magnitude == 30.0
    
    def test_check_ram_survival(self):
        """RAM below 400 MB → SURVIVAL."""
        assert check_ram_threshold(100 * ureg.MB) == "SURVIVAL"
    
    def test_check_ram_balanced(self):
        """RAM between 800-1500 MB → BALANCED."""
        assert check_ram_threshold(1000 * ureg.MB) == "BALANCED"
    
    def test_check_ram_normal(self):
        """RAM above 1500 MB → NORMAL."""
        assert check_ram_threshold(2000 * ureg.MB) == "NORMAL"
    
    def test_thresholds_dict(self):
        """get_thresholds returns valid dict."""
        d = get_thresholds()
        assert "ram_survival" in d
        assert "400 megabyte" in d["ram_survival"]
    
    
    def test_log_rotation_unit(self):
        """LOG_ROTATION uses correct units."""
        assert LOG_ROTATION.to("byte").magnitude == 50_000_000.0
    
    def test_dimensionless_token_quota(self):
        """Token quota is dimensionless."""
        from fangbridge.utils.pint_units import TOKEN_QUOTA_DAILY
        assert TOKEN_QUOTA_DAILY is not None
        assert TOKEN_QUOTA_DAILY.magnitude == 500

    def test_unit_conversion_safety(self):
        """Pint prevents unit mismatch errors."""
        # This would raise if we compared MB to seconds
        with pytest.raises(Exception):
            _ = RAM_SURVIVAL < CACHE_TTL  # MB vs seconds

import sys, os, pytest
sys.path.insert(0, "src")
class TestPintDeep:
    def test_convert_mb_gb(self):
        from fangbridge.utils.pint_units import convert_to_mb
        r = convert_to_mb("2 GB")
        assert r > 1900  # ~2000 MB
    
    def test_convert_mb_mb(self):
        from fangbridge.utils.pint_units import convert_to_mb
        r = convert_to_mb("500 MB")
        assert 400 < r < 600
    
    def test_economy_trigger_constant(self):
        from fangbridge.utils.pint_units import RAM_ECONOMY, check_ram_threshold, ureg
        assert RAM_ECONOMY.magnitude == 800
        assert check_ram_threshold(500 * ureg.MB) == "ECONOMY"
