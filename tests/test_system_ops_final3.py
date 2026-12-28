import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestSystemOpsFinal3:
    def test_health_has_ram(self):
        from fangbridge.agents.system_ops import SystemOps
        s = SystemOps()
        result = asyncio.run(s.health_check())
        checks = result.get("checks", {})
        assert "ram_free_mb" in checks
    
    def test_health_has_status(self):
        from fangbridge.agents.system_ops import SystemOps
        s = SystemOps()
        result = asyncio.run(s.health_check())
        checks = result.get("checks", {})
        assert checks.get("status") in ("ok", "warn", "critical")
    
    def test_predictive_returns(self):
        from fangbridge.agents.system_ops import SystemOps
        s = SystemOps()
        result = asyncio.run(s.predictive_scan())
        assert isinstance(result, (dict, list, str))
