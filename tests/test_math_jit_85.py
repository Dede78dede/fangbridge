import sys, os, pytest
sys.path.insert(0, "src")
class TestMathJIT85:
    def test_math_jit_has_numba(self):
        from fangbridge.utils.math_jit import HAS_NUMBA
        assert isinstance(HAS_NUMBA, bool)
    
    def test_math_jit_cosine_exists(self):
        from fangbridge.utils.math_jit import jit_cosine
        assert callable(jit_cosine)
    
    def test_math_jit_cosine_compute(self):
        from fangbridge.utils.math_jit import get_optimal_cosine
        result = get_optimal_cosine([1.0, 0.0], [1.0, 0.0])
        assert isinstance(result, (int, float))
        assert abs(result - 1.0) < 0.1
    
    def test_math_jit_ebbinghaus_exists(self):
        from fangbridge.utils.math_jit import jit_ebbinghaus
        assert callable(jit_ebbinghaus)
