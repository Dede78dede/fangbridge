import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestSystemOpsFinal2:
    def test_system_ops_health_ram(self):
        from fangbridge.agents.system_ops import SystemOps
        s = SystemOps()
        result = asyncio.run(s.health_check())
        assert "ram" in str(result).lower()
    
    def test_system_ops_predictive_returns(self):
        from fangbridge.agents.system_ops import SystemOps
        s = SystemOps()
        result = asyncio.run(s.predictive_scan())
        assert isinstance(result, (dict, list, str))
    
    def test_system_ops_methods_exist(self):
        from fangbridge.agents.system_ops import SystemOps
        s = SystemOps()
        assert callable(s.health_check)
        assert callable(s.predictive_scan)
