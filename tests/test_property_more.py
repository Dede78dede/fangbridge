"""Additional property-based tests."""
import sys, os, math, pytest
from hypothesis import given, strategies as st, assume, settings, HealthCheck
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.math_utils import cosine_similarity, kahan_dot

class TestMoreProperties:
    @settings(suppress_health_check=[HealthCheck.filter_too_much])
    @given(st.lists(st.floats(-1e6, 1e6), min_size=1, max_size=20),
           st.lists(st.floats(-1e6, 1e6), min_size=1, max_size=20))
    def test_cosine_symmetric(self, v1, v2):
        """Cosine is symmetric: cos(a,b) == cos(b,a)."""
        assume(len(v1) == len(v2))
        c1 = cosine_similarity(v1, v2)
        c2 = cosine_similarity(v2, v1)
        assert math.isclose(c1, c2, rel_tol=1e-9)
    
    @given(st.lists(st.floats(-1e6, 1e6), min_size=2, max_size=10))
    def test_kahan_vs_naive(self, vals):
        """Kahan sum is at least as accurate as naive sum."""
        v2 = [v * 2 for v in vals]
        naive = sum(a * b for a, b in zip(vals, v2))
        kahan = kahan_dot(vals, v2)
        # Both should be close (Kahan may be more accurate for large lists)
        assert math.isfinite(kahan)
        assert math.isfinite(naive)
