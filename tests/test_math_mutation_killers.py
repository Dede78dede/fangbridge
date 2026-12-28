"""Targeted tests to kill surviving mutation mutants (>80% score)."""
import sys, os, math, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.math_utils import (cosine_similarity, kahan_dot, 
    ebbinghaus_weight, condition_number, fuzzy_equal, numpy_cosine)

class TestKillCosineSurvivors:
    def test_cosine_with_rel_tol(self):
        """Kill: rel_tol parameter mutate."""
        c = cosine_similarity([1.0, 2.0], [1.0, 2.0], rel_tol=1e-6)
        assert math.isclose(c, 1.0)
    
    def test_cosine_zero_vector(self):
        """Kill: division by zero mutate."""
        c = cosine_similarity([0.0, 0.0], [1.0, 1.0])
        assert -1.0 <= c <= 1.0
    
    def test_cosine_single_element(self):
        """Kill: loop edge case."""
        c = cosine_similarity([5.0], [5.0])
        assert math.isclose(c, 1.0)
    
    def test_cosine_opposite(self):
        """Kill: negative extreme."""
        c = cosine_similarity([1.0], [-1.0])
        assert math.isclose(c, -1.0)
    
    def test_cosine_large_values(self):
        """Kill: overflow edge."""
        c = cosine_similarity([1e6, 2e6], [3e6, 4e6])
        assert -1.0 <= c <= 1.0

class TestKillKahanSurvivors:
    def test_kahan_empty(self):
        """Kill: empty sum edge."""
        d = kahan_dot([], [])
        assert d == 0.0
    
    def test_kahan_single(self):
        """Kill: single element."""  
        d = kahan_dot([3.0], [4.0])
        assert math.isclose(d, 12.0)
    
    def test_kahan_negative(self):
        """Kill: negative values."""
        d = kahan_dot([1.0, -2.0], [3.0, 4.0])
        assert math.isclose(d, -5.0)
    
    def test_kahan_large_array(self):
        """Kill: large array."""
        v = list(range(50))
        d = kahan_dot(v, v)
        assert d > 0

class TestKillEbbinghausSurvivors:
    def test_ebbinghaus_with_tau(self):
        """Kill: tau parameter mutate."""
        d1 = ebbinghaus_weight(10, tau=12.0)
        d2 = ebbinghaus_weight(10, tau=24.0)
        assert d1 <= d2  # Shorter tau = faster decay
    
    def test_ebbinghaus_negative_age(self):
        """Kill: negative age raises ValueError."""
        with pytest.raises(ValueError, match="age_hours"):
            ebbinghaus_weight(-5, tau=24)

class TestKillConditionSurvivors:
    def test_condition_none(self):
        """Kill: None return edge."""
        cn = condition_number([1.0], [1.0])
        assert cn is not None
    
    def test_condition_perfect(self):
        """Kill: perfect condition."""
        cn = condition_number([1.0, 0.0], [1.0, 0.0])
        assert cn is not None

class TestKillFuzzySurvivors:
    def test_fuzzy_with_abs_tol(self):
        """Kill: abs_tol parameter."""
        assert fuzzy_equal(1.0, 1.001, abs_tol=0.01)
        assert not fuzzy_equal(1.0, 1.001, abs_tol=0.0001)
    
    def test_fuzzy_zero(self):
        """Kill: zero comparison."""
        assert fuzzy_equal(0.0, 0.0)
        assert fuzzy_equal(0.0, 1e-20)

class TestKillNumpySurvivors:
    def test_numpy_cosine_orthogonal(self):
        """Kill: numpy fallback path."""
        c = numpy_cosine([1.0, 0.0], [0.0, 1.0])
        assert math.isclose(c, 0.0, abs_tol=1e-9)
    
    def test_numpy_cosine_same(self):
        """Kill: numpy same vector."""
        c = numpy_cosine([1.0, 2.0], [1.0, 2.0])
        assert math.isclose(c, 1.0, rel_tol=1e-9)
    
    def test_numpy_cosine_zero(self):
        """Kill: numpy with zero."""
        c = numpy_cosine([0.0, 0.0], [1.0, 1.0])
        assert -1.0 <= c <= 1.0
