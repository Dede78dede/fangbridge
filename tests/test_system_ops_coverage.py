"""SystemOps advanced coverage."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.system_ops import SystemOps

class TestSystemOpsCoverage:
    def test_health_multiple_calls(self):
        ops = SystemOps()
        for _ in range(5):
            r = asyncio.run(ops.health_check())
            assert "ts" in r
            assert r["checks"]["ram_free_mb"] >= 0
    
    def test_predictive_scan_fields(self):
        ops = SystemOps()
        r = asyncio.run(ops.predictive_scan())
        for field in ["ram_free_mb", "disk_free_gb", "prediction"]:
            assert field in r
    
    def test_ram_positive(self):
        ops = SystemOps()
        ram = asyncio.run(ops._free_ram())
        assert isinstance(ram, int)
        assert ram >= 0
    
    def test_disk_positive(self):
        ops = SystemOps()
        disk = asyncio.run(ops._free_disk())
        assert isinstance(disk, float)
        assert disk >= 0.0
