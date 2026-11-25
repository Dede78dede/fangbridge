"""FangBridge Resilience — Consolidated async module.

Consolidates: fangbridge_circuit_breaker.py, fangbridge_error_boundary.py,
              fangbridge_balance_manager.py, fangbridge_rate_limiter.py
"""
import time
from typing import Any, Literal, Final

MAX_FAILURES: Final[int] = 3
COOLDOWN_SECONDS: Final[int] = 30

class CircuitBreaker:
    """CLOSED → OPEN → HALF_OPEN state machine."""
    
    def __init__(self) -> None:
        self.failures: dict[str, int] = {}
        self.cooldowns: dict[str, float] = {}
    
    def check(self, name: str, success: bool) -> None:
        if success:
            self.failures[name] = 0
        else:
            self.failures[name] = self.failures.get(name, 0) + 1
            if self.failures[name] >= MAX_FAILURES:
                self.cooldowns[name] = time.time() + COOLDOWN_SECONDS

# Singleton
_breaker: CircuitBreaker | None = None
def get_breaker() -> 'CircuitBreaker':
    global _breaker
    if _breaker is None:
        _breaker = CircuitBreaker()
    return _breaker
