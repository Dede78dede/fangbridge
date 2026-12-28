"""Performance benchmarks for FangBridge core operations."""
import pytest
pytest.importorskip("pytest_benchmark", reason="pytest-benchmark not installed")
import sys, os, pytest

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.math_utils import cosine_similarity, ebbinghaus_weight, kahan_dot

@pytest.mark.benchmark(min_rounds=10, max_time=1.0)
def test_cosine_benchmark(benchmark):
    """Benchmark cosine similarity on 100-dim vectors."""
    v1 = list(range(100))
    v2 = list(range(100))
    result = benchmark(cosine_similarity, v1, v2)
    assert result == 1.0

@pytest.mark.benchmark(min_rounds=10, max_time=1.0)
def test_ebbinghaus_benchmark(benchmark):
    """Benchmark Ebbinghaus weight computation."""
    result = benchmark(ebbinghaus_weight, 24.0)
    assert 0.3 < result < 0.4

@pytest.mark.benchmark(min_rounds=10, max_time=1.0)  
def test_kahan_benchmark(benchmark):
    """Benchmark Kahan summation on 1000-dim vectors."""
    v1 = [1.0] * 1000
    v2 = [2.0] * 1000
    result = benchmark(kahan_dot, v1, v2)
    assert result == pytest.approx(2000.0, rel=1e-9)
