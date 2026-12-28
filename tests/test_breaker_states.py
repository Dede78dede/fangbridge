"""Circuit breaker state machine tests."""
import sys, os, time, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.resilience.defense import CircuitBreaker, MAX_FAILURES, COOLDOWN_SECONDS

class TestBreakerStates:
    def test_initial_state(self):
        cb = CircuitBreaker()
        assert cb.failures == {}
        assert cb.cooldowns == {}
    
    def test_transition_to_open(self):
        """After MAX_FAILURES failures, provider gets cooldown."""
        cb = CircuitBreaker()
        for _ in range(MAX_FAILURES):
            cb.check("test_prov", False)
        assert "test_prov" in cb.cooldowns
    
    def test_cooldown_duration(self):
        """Cooldown is set COOLDOWN_SECONDS in the future."""
        cb = CircuitBreaker()
        for _ in range(MAX_FAILURES):
            cb.check("test_prov2", False)
        cooldown_end = cb.cooldowns["test_prov2"]
        now = time.time()
        assert cooldown_end > now
        assert cooldown_end < now + COOLDOWN_SECONDS + 1
    
    def test_success_before_threshold(self):
        """Success before MAX_FAILURES resets counter."""
        cb = CircuitBreaker()
        cb.check("test_prov3", False)
        cb.check("test_prov3", False)
        cb.check("test_prov3", True)  # 2 fails + 1 success = reset
        assert cb.failures.get("test_prov3", 0) == 0
    
    def test_constants_are_positive(self):
        """MAX_FAILURES and COOLDOWN_SECONDS are positive."""
        assert MAX_FAILURES > 0
        assert COOLDOWN_SECONDS > 0
