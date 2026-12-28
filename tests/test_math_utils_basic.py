import sys, os, pytest
sys.path.insert(0, "src")
class TestMathUtilsBasic:
    def test_math_functions_exist(self):
        from fangbridge.utils.math_utils import cosine_similarity, sigmoid, safe_sqrt
        assert callable(cosine_similarity)
        assert callable(sigmoid)
        assert callable(safe_sqrt)
    
    def test_cosine_same(self):
        from fangbridge.utils.math_utils import cosine_similarity
        r = cosine_similarity([1.0, 0.0], [1.0, 0.0])
        assert abs(r - 1.0) < 0.01
    
    def test_sigmoid_range(self):
        from fangbridge.utils.math_utils import sigmoid
        for x in [-10, 0, 10]:
            r = sigmoid(x)
            assert 0 <= r <= 1
