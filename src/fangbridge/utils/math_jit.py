"""FangBridge Math — JIT-accelerated (numba optional).

Falls back to pure Python if numba not installed.
"""
import math
from typing import Any, Optional

# Try numba JIT
try:
    from numba import jit, float64, int64
    HAS_NUMBA = True
except ImportError:
    # Create a no-op decorator
    def jit(*args: Any, **kwargs: Any) -> Any:  # type: ignore[no-untyped-def]
        def decorator(func):  # type: ignore[no-untyped-def]
            return func
        return decorator
    HAS_NUMBA = False

@jit(nopython=True, cache=True)  # type: ignore[no-untyped-def, untyped-decorator]
def jit_cosine(v1: "list[float]", v2: "list[float]") -> float:  # type: ignore
    """JIT-compiled cosine similarity (numba)."""
    dot = 0.0
    norm1 = 0.0
    norm2 = 0.0
    n = len(v1)
    for i in range(n):
        a = v1[i]
        b = v2[i]
        dot += a * b
        norm1 += a * a
        norm2 += b * b
    
    if norm1 == 0.0 or norm2 == 0.0:
        return 0.0
    
    cos = dot / (math.sqrt(norm1) * math.sqrt(norm2))
    if cos > 1.0:
        return 1.0
    if cos < -1.0:
        return -1.0
    return cos

@jit(nopython=True, cache=True)  # type: ignore[no-untyped-def, untyped-decorator]
def jit_ebbinghaus(age_hours: float, tau: float = 24.0) -> float:
    """JIT-compiled Ebbinghaus decay."""
    if age_hours < 0.0 or tau <= 0.0:
        return 1.0
    exponent = -age_hours / tau
    if exponent < -700.0:
        return 0.0
    return math.exp(exponent)

def get_optimal_cosine(v1: list[float], v2: list[float]) -> float:
    """Select fastest implementation: numba > numpy > pure Python."""
    if HAS_NUMBA and len(v1) > 50:
        return jit_cosine(v1, v2)
    try:
        from fangbridge.utils.math_utils import numpy_cosine
        return numpy_cosine(v1, v2)
    except ImportError:
        pass
    from fangbridge.utils.math_utils import cosine_similarity
    return cosine_similarity(v1, v2)
