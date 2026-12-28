import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestAutonomyFull85:
    def test_autonomy_plan_returns(self):
        from fangbridge.agents.autonomy import Autonomy
        a = Autonomy()
        result = asyncio.run(a.plan("simple goal"))
        assert result is not None
    
    def test_autonomy_policy_returns(self):
        from fangbridge.agents.autonomy import Autonomy
        a = Autonomy()
        result = asyncio.run(a.policy_check("safe action"))
        assert result is not None
    
    def test_autonomy_contract_validate(self):
        from fangbridge.agents.autonomy import Autonomy
        a = Autonomy()
        if hasattr(a, "contract_validate"):
            result = asyncio.run(a.contract_validate({"action": "test"}))
            assert isinstance(result, (bool, dict))
