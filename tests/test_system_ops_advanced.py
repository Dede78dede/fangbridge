"""Advanced SystemOps tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.system_ops import SystemOps

class TestSystemOpsAdvanced:
    def test_health_check_status(self):
        ops = SystemOps()
        result = asyncio.run(ops.health_check())
        assert result["checks"]["status"] in ["ok", "warning"]
    
    def test_predictive_scan_structure(self):
        ops = SystemOps()
        result = asyncio.run(ops.predictive_scan())
        assert result["prediction"] in ["stable", "risk"]
    
    def test_free_ram_positive(self):
        ops = SystemOps()
        ram = asyncio.run(ops._free_ram())
        assert ram >= 0
    
    def test_free_disk_positive(self):
        ops = SystemOps()
        disk = asyncio.run(ops._free_disk())
        assert disk >= 0.0
