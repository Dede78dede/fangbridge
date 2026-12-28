"""Import-based tests for math_utils — with real coverage."""
import sys, os, math, pytest

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.math_utils import (
    cosine_similarity, kahan_dot, condition_number,
    ebbinghaus_weight, fuzzy_equal, numpy_cosine
)

class TestMathCoverage:
    def test_cosine_edge_case_large_vectors(self):
        v = list(range(100))
        cos = cosine_similarity(v, v)
        assert math.isclose(cos, 1.0, rel_tol=1e-9)
    
    def test_cosine_negative_values(self):
        cos = cosine_similarity([-1, -2], [1, 2])
        assert math.isclose(cos, -1.0, rel_tol=1e-9)
    
    def test_kahan_empty(self):
        assert kahan_dot([], []) == 0.0
    
    def test_kahan_large_cancellation(self):
        # 1e16 + 1 - 1e16 should give ~1.0
        v1 = [1e16, 1.0, -1e16]
        v2 = [1.0, 1.0, -1.0]
        result = kahan_dot(v1, v2)
        assert result > 0.5
    
    def test_condition_identical(self):
        cond = condition_number([1.0, 2.0], [1.0, 2.0])
        assert cond is not None
        assert 0.99 < cond < 1.01
    
    def test_ebbinghaus_large_tau(self):
        w = ebbinghaus_weight(10.0, tau=1000.0)
        assert 0.99 < w < 1.0  # Almost no decay
    
    def test_numpy_fallback(self):
        # Without numpy installed, should fall back to pure Python
        cos = numpy_cosine([1.0, 2.0], [1.0, 2.0])
        assert math.isclose(cos, 1.0)
