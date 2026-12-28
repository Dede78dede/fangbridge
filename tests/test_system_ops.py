"""Tests for SystemOps module."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.system_ops import SystemOps, get_system_ops

class TestSystemOps:
    def test_health_check(self):
        ops = SystemOps()
        result = asyncio.run(ops.health_check())
        assert "ts" in result
        assert "checks" in result
        assert "ram_free_mb" in result["checks"]
    
    def test_ram_status_precise(self):
        """Kill >->< at L19: status must be ok when RAM > 800."""
        ops = SystemOps()
        result = asyncio.run(ops.health_check())
        checks = result.get("checks", result)
        ram = checks.get("ram_free_mb", 0)
        status = checks.get("status", "")
        # On any real system, ram > 800 is True → status must be "ok"
        # If > mutated to <, ram < 800 is False → status becomes "warning"
        if ram > 800:
            assert status == "ok", f"Expected 'ok' when ram={ram} > 800, got '{status}'"
    
    def test_predictive_scan(self):
        ops = SystemOps()
        result = asyncio.run(ops.predictive_scan())
        assert "ram_free_mb" in result
        assert "disk_free_gb" in result
        assert "prediction" in result

class TestSystemOpsSingleton:
    def test_same_instance(self):
        o1 = get_system_ops()
        o2 = get_system_ops()
        assert o1 is o2
