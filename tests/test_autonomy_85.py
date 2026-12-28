import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestAutonomy85:
    def test_autonomy_plan_result(self):
        from fangbridge.agents.autonomy import Autonomy
        a = Autonomy()
        result = asyncio.run(a.plan("test goal"))
        assert isinstance(result, (list, dict, str))
    
    def test_autonomy_policy_check(self):
        from fangbridge.agents.autonomy import Autonomy
        a = Autonomy()
        result = asyncio.run(a.policy_check("read file"))
        assert isinstance(result, (bool, dict, str))
    
    def test_autonomy_contract(self):
        from fangbridge.agents.autonomy import Autonomy
        a = Autonomy()
        if hasattr(a, "contract_validate"):
            result = asyncio.run(a.contract_validate({"test": "data"}))
            assert isinstance(result, (bool, dict))
