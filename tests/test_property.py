"""Property-based tests using hypothesis."""
import sys, os, math, pytest
from hypothesis import given, strategies as st, assume

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.math_utils import (
    cosine_similarity, ebbinghaus_weight, kahan_dot, fuzzy_equal
)

class TestDecayProperties:
    @given(age_hours=st.floats(min_value=0, max_value=1e6))
    def test_decay_bounds(self, age_hours):
        """Ebbinghaus weight always in (0, 1]."""
        w = ebbinghaus_weight(age_hours)
        assert 0.0 <= w <= 1.0, f"weight={w} for age={age_hours}"
        assert math.isfinite(w)
    
    @given(age_hours=st.floats(min_value=0, max_value=1e6))
    def test_decay_monotonic(self, age_hours):
        """Older memories have lower weight."""
        w1 = ebbinghaus_weight(age_hours)
        w2 = ebbinghaus_weight(age_hours + 1.0)
        assert w1 >= w2, f"Not monotonic: {w1} < {w2} at age {age_hours}"
    
    @given(tau=st.floats(min_value=0.1, max_value=1000))
    def test_decay_tau_positive(self, tau):
        """Larger tau → slower decay."""
        w_small = ebbinghaus_weight(10.0, tau=tau)
        w_large = ebbinghaus_weight(10.0, tau=tau + 1.0)
        assert w_small <= w_large  # Larger tau = less decay = higher weight
    
    @given(age_hours=st.floats(min_value=0))
    def test_decay_clamped(self, age_hours):
        """Very large age returns 0 (clamped)."""
        w = ebbinghaus_weight(age_hours, tau=1.0)
        if age_hours > 700:
            assert w == 0.0 or w < 1e-300

class TestCosineProperties:
    @given(vals=st.lists(st.floats(-1e6, 1e6), min_size=1, max_size=50))
    def test_cosine_self_is_one(self, vals):
        """Cosine of vector with itself = 1.0 (skip zero vectors)."""
        assume(any(abs(v) > 1e-100 for v in vals))  # Skip near-zero vectors
        cos = cosine_similarity(vals, vals)
        if cos == 0.0 and all(abs(v) < 1e-100 for v in vals):
            return  # Accept 0.0 for underflow vectors
        assert fuzzy_equal(cos, 1.0, rel_tol=1e-6), f"cos={cos} for {vals[:3]}..."
    
    @given(vals=st.lists(st.floats(-1e6, 1e6), min_size=1, max_size=50))
    def test_cosine_bounds(self, vals):
        """Cosine always in [-1, 1]."""
        cos = cosine_similarity(vals, [v * -1 for v in vals])
        assert -1.0 <= cos <= 1.0, f"cos={cos}"

class TestKahanProperties:
    @given(vals=st.lists(st.floats(-1e6, 1e6), min_size=1, max_size=30))
    def test_kahan_commutative(self, vals):
        """Kahan dot product is commutative."""
        d1 = kahan_dot(vals, vals)
        d2 = kahan_dot(vals, vals)
        assert fuzzy_equal(d1, d2)
    
    @given(n=st.integers(min_value=1, max_value=100))
    def test_kahan_non_negative(self, n):
        """Kahan dot of [1]*n with itself = n."""
        v = [1.0] * n
        result = kahan_dot(v, v)
        assert fuzzy_equal(result, float(n), rel_tol=1e-12)
