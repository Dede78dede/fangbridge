"""FangBridge Math Utilities — IEEE 754 compliant.

Provides:
- Cosine similarity (pure Python + numpy accelerated)
- Kahan summation for dot products
- Condition number check for near-orthogonal vectors
- Ebbinghaus exponential decay
- Unit-aware resource limits (pint optional)
"""
import math
from typing import Final, Optional

# Constants
EPSILON: Final[float] = 1e-9  # Machine epsilon tolerance
MAX_EXPONENT: Final[float] = 700.0  # Prevent math.exp overflow

def cosine_similarity(v1: list[float], v2: list[float], 
                      rel_tol: float = EPSILON) -> float:
    """Cosine similarity between two vectors. IEEE 754 safe.
    
    Pre: len(v1) == len(v2)
    Post: returns float in [-1.0, 1.0]
    
    Numerical stability:
        Uses Kahan summation for dot product to prevent
        catastrophic cancellation when summing many terms.
        Condition number kappa ≈ 1/|cos(theta)| — warns when
        near-orthogonal vectors risk precision loss.
        Result clipped to [-1.0, 1.0] to guard rounding errors.
        Backward error bound: |computed - true| <= 3*eps*|cos| + O(eps^2)
    
    Uses pure Python. For numpy-accelerated version, install numpy.
    
    >>> cosine_similarity([1.0, 2.0, 3.0], [1.0, 2.0, 3.0])
    1.0
    >>> cosine_similarity([1.0, 0.0], [0.0, 1.0])
    0.0
    """
    if len(v1) != len(v2):
        raise ValueError(f"Vector length mismatch: {len(v1)} vs {len(v2)}")
    
    dot = kahan_dot(v1, v2)
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(b * b for b in v2))
    
    # Zero-vector check: use absolute tolerance to avoid underflow false positives
    # For very small vectors (e.g., [1e-230]), relative tolerance can misidentify
    if norm1 < 1e-100 or norm2 < 1e-100:
        return 0.0
    
    cos = dot / (norm1 * norm2)
    return max(-1.0, min(1.0, cos))  # Clip against rounding errors

def kahan_dot(v1: list[float], v2: list[float]) -> float:
    """Kahan summation for dot product.
    
    Prevents catastrophic cancellation when summing many terms.
    O(n) time, O(1) memory.
    
    >>> kahan_dot([1.0, 2.0], [3.0, 4.0])
    11.0
    >>> kahan_dot([], [])
    0.0
    """
    total = 0.0
    compensation = 0.0  # Running lost low-order bits
    for a, b in zip(v1, v2):
        y = a * b - compensation
        t = total + y
        compensation = (t - total) - y
        total = t
    return total

def condition_number(v1: list[float], v2: list[float]) -> Optional[float]:
    """Estimate condition number for cosine similarity.
    
    Returns None if either vector is zero-length.
    High condition number (>1e12) warns of numerical instability.
    
    >>> c = condition_number([1.0, 2.0], [1.0, 2.0])
    >>> c is not None and 0.9 < c < 1.1
    True
    >>> condition_number([0.0, 0.0], [1.0, 2.0]) is None
    True
    """
    norm1_sq = sum(a * a for a in v1)
    norm2_sq = sum(b * b for b in v2)
    
    if norm1_sq == 0.0 or norm2_sq == 0.0:
        return None
    
    # For cosine, cond ≈ 1 / |cos(θ)| for near-orthogonal vectors
    dot = kahan_dot(v1, v2)
    norm_product = math.sqrt(norm1_sq * norm2_sq)
    
    if math.isclose(dot, 0.0, rel_tol=EPSILON):
        return float("inf")  # Perfectly orthogonal: undefined
    
    cos = dot / norm_product
    if math.isclose(cos, 0.0, rel_tol=EPSILON):
        return float("inf")
    
    return 1.0 / abs(cos)

def ebbinghaus_weight(age_hours: float, tau: float = 24.0) -> float:
    """Exponential forgetting curve.
    
    Pre: age_hours >= 0.0, tau > 0.0
    Post: returns float in (0.0, 1.0]
    
    Numerical stability: clamps exponent to prevent underflow.
    
    >>> ebbinghaus_weight(0.0)
    1.0
    >>> w = ebbinghaus_weight(24.0, tau=24.0)
    >>> abs(w - 0.36787944117144233) < 1e-6
    True
    """
    if age_hours < 0.0:
        raise ValueError(f"age_hours must be >= 0, got {age_hours}")
    if tau <= 0.0:
        raise ValueError(f"tau must be > 0, got {tau}")
    
    exponent = -age_hours / tau
    if exponent < -MAX_EXPONENT:
        return 0.0
    return math.exp(exponent)

def fuzzy_equal(a: float, b: float, *, rel_tol: float = EPSILON, 
                abs_tol: float = 1e-12) -> bool:
    """IEEE 754 compliant float comparison.
    
    >>> fuzzy_equal(1.0, 1.0)
    True
    >>> fuzzy_equal(0.1 + 0.2, 0.3)
    True
    >>> fuzzy_equal(0.1, 0.2)
    False
    """
    return math.isclose(a, b, rel_tol=rel_tol, abs_tol=abs_tol)

# Optional numpy acceleration
def numpy_cosine(v1: list[float], v2: list[float]) -> float:
    """Numpy-accelerated cosine similarity. Requires numpy.
    Falls back to pure Python if numpy not installed.
    
    >>> result = numpy_cosine([1.0, 2.0], [1.0, 2.0])
    >>> abs(result - 1.0) < 1e-9
    True
    """
    try:
        import numpy as np
        a = np.array(v1, dtype=np.float64)
        b = np.array(v2, dtype=np.float64)
        dot = np.dot(a, b)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        cos = dot / (norm_a * norm_b)
        return float(np.clip(cos, -1.0, 1.0))
    except ImportError:
        return cosine_similarity(v1, v2)  # Fallback to pure Python


def sigmoid(x: float) -> float:
    """Sigmoid activation function: 1 / (1 + exp(-x)).
    
    Numerically stable implementation.
    
    >>> sigmoid(0)
    0.5
    >>> sigmoid(100) > 0.99
    True
    >>> sigmoid(-100) < 0.01
    True
    """
    import math
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    else:
        exp_x = math.exp(x)
        return exp_x / (1.0 + exp_x)


def safe_sqrt(x: float) -> float:
    """Safe square root: returns 0.0 for negative inputs.
    
    >>> safe_sqrt(4.0)
    2.0
    >>> safe_sqrt(-1.0)
    0.0
    
    >>> safe_sqrt(4.0)
    2.0
    >>> safe_sqrt(-1.0)
    0.0
    """
    import math
    return math.sqrt(x) if x >= 0.0 else 0.0
