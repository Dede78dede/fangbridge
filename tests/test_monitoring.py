"""System monitoring integration tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestMonitoring:
    def test_health_check_consistent(self):
        """Multiple health checks give consistent structure."""
        from fangbridge.agents.system_ops import SystemOps
        ops = SystemOps()
        results = []
        for _ in range(3):
            r = asyncio.run(ops.health_check())
            results.append(r)
        for r in results:
            assert "ts" in r
            assert "checks" in r
            assert "ram_free_mb" in r["checks"]
            assert "status" in r["checks"]
    
    def test_predictive_disk_non_negative(self):
        """Disk free is never negative."""
        from fangbridge.agents.system_ops import SystemOps
        ops = SystemOps()
        result = asyncio.run(ops.predictive_scan())
        assert result["disk_free_gb"] >= 0.0
        assert result["ram_free_mb"] >= 0
