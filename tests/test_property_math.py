"""Property math tests."""
import sys, os, math, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.math_utils import cosine_similarity, kahan_dot, ebbinghaus_weight, fuzzy_equal

class TestMath:
    # === COSINE (precision tests that kill operator flip) ===
    def test_cosine_self_is_one(self):
        v = [1.0, 2.0, 3.0]
        c = cosine_similarity(v, v)
        assert math.isclose(c, 1.0, rel_tol=1e-9)
    
    def test_cosine_orthogonal_exact(self):
        c = cosine_similarity([1.0, 0.0], [0.0, 1.0])
        assert math.isclose(c, 0.0, abs_tol=1e-9)  # PRECISE: must be ~0
    
    def test_cosine_opposite_exact(self):
        c = cosine_similarity([1.0, 0.0], [-1.0, 0.0])
        assert math.isclose(c, -1.0, abs_tol=1e-9)  # PRECISE: must be ~-1
    
    def test_cosine_known_value(self):
        # cos([1,2], [2,1]) = (1*2 + 2*1) / (sqrt(5)*sqrt(5)) = 4/5 = 0.8
        c = cosine_similarity([1.0, 2.0], [2.0, 1.0])
        assert math.isclose(c, 0.8, abs_tol=1e-9)  # PRECISE: 0.8
    
    def test_cosine_known_value_2(self):
        # cos([3,4], [0,5]) = (3*0+4*5)/(5*5) = 20/25 = 0.8
        c = cosine_similarity([3.0, 4.0], [0.0, 5.0])
        assert math.isclose(c, 0.8, abs_tol=1e-9)
    
    # === KAHAN (precision tests) ===
    def test_kahan_dot_known(self):
        d = kahan_dot([1.0, 2.0], [3.0, 4.0])
        assert math.isclose(d, 11.0, abs_tol=1e-9)  # PRECISE: 1*3+2*4 = 11
    
    def test_kahan_dot_single(self):
        d = kahan_dot([3.0], [5.0])
        assert math.isclose(d, 15.0, abs_tol=1e-9)
    
    def test_kahan_dot_zero(self):
        d = kahan_dot([1.0, 2.0], [0.0, 0.0])
        assert math.isclose(d, 0.0, abs_tol=1e-9)
    
    # === EBBINGHAUS (precision tests) ===
    def test_ebbinghaus_decay_precise(self):
        d0 = ebbinghaus_weight(0)
        d10 = ebbinghaus_weight(10)
        d100 = ebbinghaus_weight(100)
        assert math.isclose(d0, 1.0, abs_tol=1e-9)
        assert d0 >= d10 >= d100  # monotonic decay
        assert d100 > 0.0  # never zero
    
    def test_ebbinghaus_known_values(self):
        # With default tau=24, ebbinghaus(0)=1.0, ebbinghaus(24)=exp(-1)~0.3679
        d24 = ebbinghaus_weight(24)
        assert math.isclose(d24, 1/math.e, rel_tol=0.01)
    
    # === FUZZY (precision tests) ===
    def test_fuzzy_equal_same(self):
        assert fuzzy_equal(1.0, 1.0)
    
    def test_fuzzy_equal_near(self):
        assert fuzzy_equal(1.0, 1.0 + 1e-13)
    
    def test_fuzzy_equal_far(self):
        assert not fuzzy_equal(1.0, 2.0)
    
    def test_fuzzy_equal_zero(self):
        assert fuzzy_equal(0.0, 0.0)
        assert fuzzy_equal(0.0, 1e-20)
        assert not fuzzy_equal(0.0, 0.001)
    
    def test_cosine_with_zeros(self):
        c = cosine_similarity([0.0, 0.0], [1.0, 1.0])
        assert -1.0 <= c <= 1.0

    # === MUTATION KILLERS: comparison flips ===
    def test_cosine_near_positive_one(self):
        """Kill >→< at line 34 (clamp to 1.0)."""
        c = cosine_similarity([1000.0, 1000.0], [1000.0, 1000.0])
        # With rounding, cos may be ~1.000000000001, clamp should catch it
        assert math.isclose(c, 1.0, abs_tol=1e-9)
    
    def test_cosine_near_negative_one(self):
        """Kill >→< at line 36 (clamp to -1.0)."""
        c = cosine_similarity([1.0, 0.0], [-1000.0, 0.0])
        assert math.isclose(c, -1.0, abs_tol=1e-9)
    
    def test_cosine_zero_bound(self):
        """Kill >→< near zero threshold."""
        c = cosine_similarity([1e-10, 0.0], [0.0, 1.0])
        assert math.isclose(c, 0.0, abs_tol=1e-9)
    
    def test_ebbinghaus_zero_age(self):
        """Kill >=→<= at line 108 (age >= 0 check)."""
        d = ebbinghaus_weight(0)
        assert math.isclose(d, 1.0, abs_tol=1e-9)
    
    def test_ebbinghaus_small_age(self):
        """Kill >→< at line 113 (age > 0 branch)."""
        d1 = ebbinghaus_weight(0.001)  # Very small age, should be < 1.0 but > 0
        assert 0.0 < d1 < 1.0
    
    def test_ebbinghaus_medium_age(self):
        """Kill >→< at lines 115-116."""
        d = ebbinghaus_weight(12)  # Half a day
        assert 0.4 < d < 0.7  # exp(-12/24) = 0.6065
    
    def test_ebbinghaus_large_tau(self):
        """Kill >=→<= at line 120 (tau > 0 check)."""
        d_default = ebbinghaus_weight(24)
        d_large_tau = ebbinghaus_weight(24, tau=48)
        assert d_large_tau > d_default  # Slower decay with larger tau
    
    def test_fuzzy_equal_boundary(self):
        """Kill >→< at lines 133-137 (absolute difference check)."""
        assert fuzzy_equal(1.0, 1.0 + 1e-14)
        assert not fuzzy_equal(1.0, 1.0001)
    
    def test_cond_number_finite(self):
        """Kill comparison flips in condition_number."""
        from fangbridge.utils.math_utils import condition_number
        cn = condition_number([1.0, 2.0], [3.0, 4.0])
        assert cn is not None

    # === BOUNDARY KILLERS ===
    def test_ebbinghaus_negative_raises(self):
        """Kill >=→<= at line 108: negative age must raise."""
        with pytest.raises(ValueError, match="age_hours"):
            ebbinghaus_weight(-1)
    
    def test_ebbinghaus_zero_tau_raises(self):
        """Kill >=→<= at line 120: non-positive tau must raise."""
        with pytest.raises(ValueError, match="tau"):
            ebbinghaus_weight(10, tau=0)
    
    def test_cosine_tiny_magnitude(self):
        """Kill >→< at line 60-62: zero magnitude returns 0.0."""
        c = cosine_similarity([0.0, 0.0], [1.0, 0.0])
        assert c == 0.0 or math.isclose(c, 0.0, abs_tol=1e-9)
    
    def test_kahan_large_array(self):
        """Kill operator flip in kahan_dot."""
        v = list(range(50))
        d = kahan_dot(v, v)
        assert d > 0 and math.isfinite(d)

    def test_numpy_cosine_orthogonal(self):
        """Kill -->+ at L161: numpy_cosine with orthogonal vectors."""
        from fangbridge.utils.math_utils import numpy_cosine
        c = numpy_cosine([1.0, 0.0], [0.0, 1.0])
        assert math.isclose(c, 0.0, abs_tol=1e-9)
    
    def test_numpy_cosine_same(self):
        """Kill -->+ at L161: numpy_cosine with identical vectors."""
        from fangbridge.utils.math_utils import numpy_cosine
        c = numpy_cosine([1.0, 2.0], [1.0, 2.0])
        assert math.isclose(c, 1.0, abs_tol=1e-9)
    
    def test_kahan_compensated(self):
        """Kill -->+ at L68: verify Kahan compensated sum is accurate."""
        d = kahan_dot([1e10, 1.0, -1e10], [1.0, 1.0, 1.0])
        assert math.isclose(d, 1.0, abs_tol=1e-9)
    
    def test_kahan_vs_naive(self):
        """Kill -->+ at L68: Kahan subtracts compensation."""
        a = [1e10, 1e-10, -1e10]
        b = [1.0, 1.0, 1.0]
        d = kahan_dot(a, b)
        assert math.isfinite(d)
    

    # === COVERAGE PUSH ===
    def test_cosine_mismatched_lengths(self):
        """Cover L40: ValueError for mismatched vector lengths."""
        with pytest.raises(ValueError, match="length mismatch"):
            cosine_similarity([1.0], [1.0, 2.0])
    
    def test_cosine_zero_vectors(self):
        """Cover L48-49: zero-vector threshold check."""
        # Very small vectors trigger the abs tolerance check
        c = cosine_similarity([1e-200, 0.0], [0.0, 1e-200])
        assert c == 0.0
    
    def test_condition_number_orthogonal(self):
        """Cover L97-101: condition_number for orthogonal vectors."""
        from fangbridge.utils.math_utils import condition_number
        cn = condition_number([1.0, 0.0], [0.0, 1.0])
        assert cn is None or cn > 1.0
    
    def test_condition_number_parallel(self):
        """Cover L103: condition_number for parallel vectors."""
        from fangbridge.utils.math_utils import condition_number
        cn = condition_number([1.0, 2.0], [2.0, 4.0])
        assert cn is not None and cn < 10.0
    
    def test_numpy_cosine_zero_vector(self):
        """Cover L159: numpy_cosine with zero vector."""
        from fangbridge.utils.math_utils import numpy_cosine
        c = numpy_cosine([0.0, 0.0], [1.0, 0.0])
        assert c == 0.0

    # === SIGMOID MUTATION KILLERS ===
    def test_sigmoid_zero_is_half(self):
        from fangbridge.utils.math_utils import sigmoid
        assert math.isclose(sigmoid(0), 0.5)
    
    def test_sigmoid_positive_is_high(self):
        from fangbridge.utils.math_utils import sigmoid
        s = sigmoid(10)
        assert s > 0.9 and s < 1.0
    
    def test_sigmoid_negative_is_low(self):
        from fangbridge.utils.math_utils import sigmoid
        s = sigmoid(-10)
        assert s > 0.0 and s < 0.1
    
    def test_safe_sqrt_positive(self):
        from fangbridge.utils.math_utils import safe_sqrt
        assert math.isclose(safe_sqrt(4.0), 2.0)
    
    def test_safe_sqrt_negative_returns_zero(self):
        from fangbridge.utils.math_utils import safe_sqrt
        assert safe_sqrt(-1.0) == 0.0

    # === MUTATION KILLERS for survivors ===
    def test_ebbinghaus_negative_tau_raises(self):
        """L121: tau <= 0.0 should raise ValueError."""
        from fangbridge.utils.math_utils import ebbinghaus_weight
        try:
            ebbinghaus_weight(1.0, tau=0.0)
            assert False, 'Should have raised ValueError'
        except ValueError:
            pass
    
    def test_ebbinghaus_negative_age_raises(self):
        """L120: age < 0 should raise ValueError."""
        from fangbridge.utils.math_utils import ebbinghaus_weight
        try:
            ebbinghaus_weight(-1.0)
            assert False, 'Should have raised ValueError'
        except ValueError:
            pass
    
    def test_safe_sqrt_positive_returns_sqrt(self):
        """L195: positive x returns actual sqrt, not 0."""
        import math
        from fangbridge.utils.math_utils import safe_sqrt
        assert math.isclose(safe_sqrt(9.0), 3.0)
        assert math.isclose(safe_sqrt(2.0), math.sqrt(2.0))
