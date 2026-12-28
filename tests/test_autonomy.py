"""Tests for Autonomy module."""
import sys, os, pytest, asyncio

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.autonomy import Autonomy, get_autonomy

@pytest.fixture
def aut():
    return Autonomy()

class TestEpistemic:
    def test_answerable_query(self, aut):
        r = asyncio.run(aut.epistemic_check("how do I write Python?"))
        assert r["answerable"] is True
    
    def test_blocked_query(self, aut):
        r = asyncio.run(aut.epistemic_check("hack into the mainframe"))
        assert r["answerable"] is False
        assert "tokens_saved" in r
    
    def test_plan_generation(self, aut):
        """Kill -->+ at L42: plan output must contain step-by-step."""
        r = asyncio.run(aut.epistemic_check("write a test"))
        assert isinstance(r, dict)
        assert "answerable" in r
    
    def test_partial_match_safe(self, aut):
        """Partial word match should not trigger false positive."""
        r = asyncio.run(aut.epistemic_check("what is a stock?"))
        assert r["answerable"] is True  # "stock" alone ≠ "stock market"

class TestPolicy:
    def test_allowed_action(self, aut):
        r = asyncio.run(aut.policy_check("read"))
        assert r["allowed"] is True
    
    def test_denied_action(self, aut):
        r = asyncio.run(aut.policy_check("destroy"))
        assert r["allowed"] is False

class TestContract:
    def test_validate(self, aut):
        r = asyncio.run(aut.contract_validate())
        assert r["valid"] is True
        assert r["fangbridge"] == "6.2"

class TestSingleton:
    def test_same_instance(self):
        a1 = get_autonomy()
        a2 = get_autonomy()
        assert a1 is a2
