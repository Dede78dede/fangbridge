"""Full system ops tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestSystemOpsFull:
    def test_health_has_required_fields(self):
        from fangbridge.agents.system_ops import SystemOps
        ops = SystemOps()
        r = asyncio.run(ops.health_check())
        for field in ["ts", "checks"]: assert field in r
        for field in ["ram_free_mb", "status"]: assert field in r["checks"]
    def test_predictive_fields(self):
        from fangbridge.agents.system_ops import SystemOps
        ops = SystemOps()
        r = asyncio.run(ops.predictive_scan())
        for field in ["ram_free_mb", "disk_free_gb", "prediction"]: assert field in r
    def test_free_ram_positive(self):
        from fangbridge.agents.system_ops import SystemOps
        ops = SystemOps()
        ram = asyncio.run(ops._free_ram())
        assert ram >= 0
    def test_free_disk_positive(self):
        from fangbridge.agents.system_ops import SystemOps
        ops = SystemOps()
        disk = asyncio.run(ops._free_disk())
        assert disk >= 0.0
