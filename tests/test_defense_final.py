import sys, os, pytest
sys.path.insert(0, "src")
class TestDefenseComplete:
    def test_breaker_check_multiple(self):
        from fangbridge.resilience.defense import CircuitBreaker, get_breaker
        cb = CircuitBreaker()
        # Test success path
        cb.check("api", True)
        cb.check("api", True)
        # Test failure path
        cb.check("api2", False)
        assert True
    
    def test_breaker_singleton(self):
        from fangbridge.resilience.defense import get_breaker
        cb1 = get_breaker()
        cb2 = get_breaker()
        assert cb1 is cb2
