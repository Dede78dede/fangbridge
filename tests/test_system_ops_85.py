import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestSystemOps85:
    def test_system_ops_health_async(self):
        from fangbridge.agents.system_ops import SystemOps
        s = SystemOps()
        result = asyncio.run(s.health_check())
        assert isinstance(result, dict)
    
    def test_system_ops_predictive_async(self):
        from fangbridge.agents.system_ops import SystemOps
        s = SystemOps()
        result = asyncio.run(s.predictive_scan())
        assert isinstance(result, (dict, list, str))
    
    def test_system_ops_has_methods(self):
        from fangbridge.agents.system_ops import SystemOps
        s = SystemOps()
        assert callable(s.health_check)
        assert callable(s.predictive_scan)
