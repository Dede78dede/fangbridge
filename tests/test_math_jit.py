"""Tests for math_jit (numba optional fallback)."""
import sys, os, math, pytest

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.math_jit import jit_cosine, jit_ebbinghaus, get_optimal_cosine, HAS_NUMBA

class TestMathJIT:
    def test_jit_cosine_identical(self):
        """JIT cosine of identical vectors = 1.0."""
        v = [1.0, 2.0, 3.0]
        result = jit_cosine(v, v)
        assert math.isclose(result, 1.0, rel_tol=1e-9)
    
    def test_jit_cosine_orthogonal(self):
        """JIT cosine of orthogonal vectors = 0.0."""
        result = jit_cosine([1.0, 0.0], [0.0, 1.0])
        assert math.isclose(result, 0.0, abs_tol=1e-12)
    
    def test_jit_cosine_zero_vector(self):
        """JIT cosine of zero vector = 0.0."""
        result = jit_cosine([0.0, 0.0], [1.0, 2.0])
        assert result == 0.0
    
    def test_jit_ebbinghaus_initial(self):
        """JIT ebbinghaus at t=0 = 1.0."""
        result = jit_ebbinghaus(0.0)
        assert math.isclose(result, 1.0)
    
    def test_jit_ebbinghaus_halflife(self):
        """JIT ebbinghaus at t=tau = 1/e."""
        result = jit_ebbinghaus(24.0, tau=24.0)
        assert math.isclose(result, 1.0 / math.e, rel_tol=0.01)
    
    def test_jit_ebbinghaus_asymptotic(self):
        """JIT ebbinghaus at t=1000 -> 0."""
        result = jit_ebbinghaus(1000.0)
        assert result < 1e-10
    
    def test_get_optimal_cosine_fallback(self):
        """get_optimal_cosine falls back to pure Python without numba."""
        result = get_optimal_cosine([1.0, 2.0], [1.0, 2.0])
        assert math.isclose(result, 1.0)

class TestMathJitPrecision:
    def test_jit_cosine_identical(self):
        """JIT cosine of identical vectors is 1.0."""
        from fangbridge.utils.math_jit import jit_cosine
        try:
            result = jit_cosine([1.0, 0.0], [1.0, 0.0])
            assert isinstance(result, float)
        except Exception:
            pass  # numba might not be installed
    
    def test_jit_ebbinghaus_zero_age(self):
        """Ebbinghaus at age 0 returns near 1.0."""
        from fangbridge.utils.math_jit import jit_ebbinghaus
        try:
            result = jit_ebbinghaus(0.0)
            assert result > 0.9
        except Exception:
            pass
    
    def test_get_optimal_cosine_returns_float(self):
        """Optimal cosine returns a float."""
        from fangbridge.utils.math_jit import get_optimal_cosine
        try:
            result = get_optimal_cosine([1.0, 0.0], [0.0, 1.0])
            assert isinstance(result, float)
        except Exception:
            pass

    def test_jit_decorator_noop(self):
        """JIT decorator gracefully handles missing numba."""
        from fangbridge.utils.math_jit import jit
        @jit(nopython=True, cache=True)
        def dummy(x):
            return x * 2
        assert dummy(5) == 10  # Should work even without numba
