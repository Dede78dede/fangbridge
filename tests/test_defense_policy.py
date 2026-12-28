"""Defense + Policy integration tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))  # Fase148 hermetic

class TestDefensePolicy:
    def test_policy_all_allowed_actions(self):
        from fangbridge.agents.autonomy import Autonomy
        aut = Autonomy()
        for action in aut.ALLOWED_ACTIONS:
            r = asyncio.run(aut.policy_check(action))
            assert r["allowed"] is True, f"Action {action} should be allowed"
    
    def test_defense_singleton_state_preserved(self):
        from fangbridge.resilience.defense import get_breaker
        cb = get_breaker()
        cb.check("unique_test", False)
        # Get another reference
        cb2 = get_breaker()
        assert cb2.failures.get("unique_test", 0) == 1
