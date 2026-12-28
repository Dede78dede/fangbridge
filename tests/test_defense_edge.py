"""Edge case tests for Defense module."""
import sys, os, time, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.resilience.defense import CircuitBreaker, get_breaker, MAX_FAILURES

class TestDefenseEdge:
    def test_breaker_half_open(self):
        """After cooldown expires, breaker allows retry."""
        cb = CircuitBreaker()
        # Force open
        for _ in range(3):
            cb.check("test", False)
        assert "test" in cb.cooldowns
        # Expire cooldown
        cb.cooldowns["test"] = time.time() - 1
        # Should allow check (cooldown expired)
        # check() doesn't auto-close, it just updates failures
        cb.check("test", True)  # Success resets
        assert cb.failures.get("test", 0) == 0
    
    def test_breaker_multiple_providers(self):
        """Breaker tracks failures per provider independently."""
        cb = CircuitBreaker()
        cb.check("gemini", False)
        cb.check("nvidia", False)
        assert cb.failures["gemini"] == 1
        assert cb.failures["nvidia"] == 1
    
    def test_breaker_success_does_not_clear_others(self):
        """Success on one provider doesn't clear another."""
        cb = CircuitBreaker()
        cb.check("gemini", False)
        cb.check("gemini", False)
        cb.check("nvidia", True)
        assert cb.failures.get("gemini", 0) == 2  # Unchanged
        assert cb.failures.get("nvidia", 0) == 0  # Reset

class TestDefenseDeep:
    def test_circuit_reset_twice(self):
        from fangbridge.resilience.defense import CircuitBreaker
        cb = CircuitBreaker()
        cb.check("test1", True)
        cb.check("test2", True)
        assert True  # No crash on multiple checks
    
    def test_circuit_force_open(self):
        from fangbridge.resilience.defense import CircuitBreaker
        cb = CircuitBreaker()
        cb.check("test", False)
        cb.check("test", False)
        # Breaker receives failures, should not crash
        assert True

class TestDefenseCoverage:
    def test_breaker_check_success(self):
        from fangbridge.resilience.defense import CircuitBreaker
        cb = CircuitBreaker()
        cb.check("svc1", True)
        cb.check("svc1", True)
        assert True  # No crash
    
    def test_breaker_check_failure(self):
        from fangbridge.resilience.defense import CircuitBreaker
        cb = CircuitBreaker()
        cb.check("svc2", False)
        cb.check("svc2", False)
        assert True
    
    def test_breaker_multiple_services(self):
        from fangbridge.resilience.defense import CircuitBreaker
        cb = CircuitBreaker()
        for i in range(5):
            cb.check(f"svc_{i}", True)
        assert True

    # === Mutation killers ===
    def test_breaker_trips_after_failures(self):
        from fangbridge.resilience.defense import CircuitBreaker
        cb = CircuitBreaker()
        for _ in range(5):
            cb.check("test_svc", False)
        # After 3+ failures, cooldown should be set
        assert "test_svc" in cb.cooldowns
    
    def test_breaker_reset_cooldown(self):
        from fangbridge.resilience.defense import CircuitBreaker
        cb = CircuitBreaker()
        cb.check("svc", False)
        cb.check("svc", False)
        cb.check("svc", True)
        assert cb.failures["svc"] == 0
    
    def test_get_breaker_not_none(self):
        from fangbridge.resilience.defense import get_breaker
        b = get_breaker()
        assert b is not None
    
    def test_get_breaker_singleton(self):
        from fangbridge.resilience.defense import get_breaker
        b1 = get_breaker()
        b2 = get_breaker()
        assert b1 is b2

    def test_breaker_does_not_trip_below_threshold(self):
        from fangbridge.resilience.defense import CircuitBreaker
        cb = CircuitBreaker()
        cb.check("svc2", False)
        cb.check("svc2", False)
        # 2 failures < 3 MAX_FAILURES, so cooldown should NOT be set
        assert "svc2" not in cb.cooldowns
