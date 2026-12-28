"""Property-based tests for FangBridge math_utils using Hypothesis."""
import sys, os, math
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from hypothesis import given, strategies as st, assume, settings

from fangbridge.utils.math_utils import (
    cosine_similarity, kahan_dot, ebbinghaus_weight,
    numpy_cosine, EPSILON
)

@settings(max_examples=200)
@given(
    st.lists(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e6, max_value=1e6), min_size=1, max_size=10),
    st.lists(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e6, max_value=1e6), min_size=1, max_size=10),
)
def test_cosine_in_range(v1, v2):
    """cosine_similarity must be in [-1, 1]."""
    assume(len(v1) == len(v2))
    if all(abs(x) < 1e-100 for x in v1) or all(abs(x) < 1e-100 for x in v2):
        return
    c = cosine_similarity(v1, v2)
    assert -1.0 - EPSILON <= c <= 1.0 + EPSILON, f"cosine={c}"

@settings(max_examples=100)
@given(
    st.lists(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e6, max_value=1e6), min_size=1, max_size=5),
    st.lists(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e6, max_value=1e6), min_size=1, max_size=5),
)
def test_kahan_approx_naive(v1, v2):
    """kahan_dot should be close to naive sum."""
    assume(len(v1) == len(v2))
    d_naive = sum(a * b for a, b in zip(v1, v2))
    d_kahan = kahan_dot(v1, v2)
    assert math.isfinite(d_kahan), f"kahan={d_kahan}"
    assert abs(d_kahan - d_naive) <= max(abs(d_naive) * 1e-6, 1e-9)

@settings(max_examples=200)
@given(st.floats(min_value=0, max_value=1000))
def test_ebbinghaus_range(age_hours):
    """ebbinghaus_weight must be in (0, 1]."""
    d = ebbinghaus_weight(age_hours)
    assert 0.0 < d <= 1.0, f"age={age_hours}, d={d}"

@settings(max_examples=100)
@given(
    st.floats(min_value=0, max_value=1000),
    st.floats(min_value=1, max_value=500),
)
def test_ebbinghaus_monotonic(age_hours, tau):
    """ebbinghaus_weight must decrease as age increases."""
    d1 = ebbinghaus_weight(age_hours, tau)
    d2 = ebbinghaus_weight(age_hours + 1, tau)
    assert d2 <= d1 + EPSILON, f"Not monotonic: {d1} -> {d2}"

@settings(max_examples=50, deadline=None, suppress_health_check=[__import__('hypothesis').HealthCheck.filter_too_much])
@given(
    st.lists(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e3, max_value=1e3), min_size=1, max_size=5),
    st.lists(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e3, max_value=1e3), min_size=1, max_size=5),
)
def test_numpy_cosine_matches_pure(v1, v2):
    """numpy_cosine should match cosine_similarity."""
    assume(len(v1) == len(v2))
    # Skip near-zero vectors: cosine_similarity has underflow threshold
    norm1 = math.sqrt(sum(x*x for x in v1))
    norm2 = math.sqrt(sum(x*x for x in v2))
    assume(norm1 > 1e-3 and norm2 > 1e-3)
    try:
        nc = numpy_cosine(v1, v2)
        pc = cosine_similarity(v1, v2)
        assert math.isclose(nc, pc, abs_tol=1e-3), f"numpy={nc}, pure={pc}"
    except ImportError:
        pass
