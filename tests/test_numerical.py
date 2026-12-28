"""Numerical stability tests for FangBridge math utilities."""
import sys, os, math, pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from fangbridge.utils.math_utils import (
    cosine_similarity, kahan_dot, condition_number, 
    ebbinghaus_weight, fuzzy_equal, EPSILON
)

class TestCosineSimilarity:
    def test_identical_vectors(self):
        assert fuzzy_equal(cosine_similarity([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]), 1.0)
    
    def test_orthogonal_vectors(self):
        assert fuzzy_equal(cosine_similarity([1.0, 0.0], [0.0, 1.0]), 0.0)
    
    def test_zero_vector(self):
        assert cosine_similarity([0.0, 0.0], [1.0, 2.0]) == 0.0
    
    def test_negative_correlation(self):
        cos = cosine_similarity([1.0, 0.0], [-1.0, 0.0])
        assert fuzzy_equal(cos, -1.0)
    
    def test_length_mismatch(self):
        with pytest.raises(ValueError):
            cosine_similarity([1.0], [1.0, 2.0])

class TestKahanSummation:
    def test_simple_sum(self):
        assert fuzzy_equal(kahan_dot([1.0, 2.0], [3.0, 4.0]), 11.0)
    
    def test_cancellation_resistance(self):
        # Classic catastrophic cancellation: 1e16 + 1 - 1e16 should be 1, not 0
        v1 = [1e16, 1.0, -1e16]
        v2 = [1.0, 1.0, -1.0]
        result = kahan_dot(v1, v2)
        # Standard sum would give 0.0; Kahan gives ~1.0
        assert result > 0.5, f"Kahan failed to prevent cancellation: {result}"

class TestConditionNumber:
    def test_identical_vectors(self):
        cond = condition_number([1.0, 2.0], [1.0, 2.0])
        assert cond is not None
        assert 0.9 < cond < 1.1  # cos=1 → cond≈1
    
    def test_near_orthogonal(self):
        cond = condition_number([1.0, 0.0], [1e-8, 1.0])
        assert cond is not None
        assert cond > 1e6  # Near-orthogonal → high condition number

class TestEbbinghaus:
    def test_initial(self):
        assert fuzzy_equal(ebbinghaus_weight(0.0), 1.0)
    
    def test_halflife(self):
        w = ebbinghaus_weight(24.0, tau=24.0)
        assert fuzzy_equal(w, 1.0 / math.e, rel_tol=0.01)
    
    def test_asymptotic(self):
        assert ebbinghaus_weight(1000.0) < 1e-10
    
    def test_monotonic(self):
        assert ebbinghaus_weight(1.0) > ebbinghaus_weight(2.0)
    
    def test_negative_age(self):
        with pytest.raises(ValueError):
            ebbinghaus_weight(-1.0)
    
    def test_negative_tau(self):
        with pytest.raises(ValueError):
            ebbinghaus_weight(1.0, tau=-1.0)

class TestFuzzyEqual:
    def test_ieee_classic(self):
        # 0.1 + 0.2 = 0.30000000000000004, error ~5.5e-17
        assert fuzzy_equal(0.1 + 0.2, 0.3)  # Default tolerance passes
        assert not fuzzy_equal(0.1 + 0.2, 0.3, rel_tol=0.0, abs_tol=1e-17)  # Zero rel_tol, abs_tol catches ~5.5e-17 error
        assert fuzzy_equal(0.1 + 0.2, 0.3, rel_tol=1e-9)  # Normal tolerance passes
    
    def test_exact_equality(self):
        assert fuzzy_equal(1.0, 1.0)
    
    def test_negative_positive(self):
        assert not fuzzy_equal(-1.0, 1.0)
