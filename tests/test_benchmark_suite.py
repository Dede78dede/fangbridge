"""V7.0.0: Full Benchmark Suite — latency, throughput, memory."""
import sys, os, time, asyncio, pytest
sys.path.insert(0, "src")

# Skip if pytest-benchmark not installed
benchmark = pytest.importorskip("pytest_benchmark")

_ENGRAM_INTEGRATION_ENABLED = (
    os.environ.get("FANGBRIDGE_RUN_NETWORK_INTEGRATION") == "1"
    and os.environ.get("FANG_ENGRAM_BRIDGE_FULL") == "1"
)
_ENGRAM_INTEGRATION_SKIP_REASON = (
    "benchmarks the hard-coded Engram binary and may access persistent deployment state; "
    "owner: Andrea; remedy: use a separately approved Engram integration profile with "
    "FANGBRIDGE_RUN_NETWORK_INTEGRATION=1 and FANG_ENGRAM_BRIDGE_FULL=1"
)

class TestBenchmarkEmbedding:
    def test_embed_single(self, benchmark):
        """Benchmark: single text embedding."""
        from fangbridge.utils.embedding import embed
        result = benchmark(embed, "hello world test benchmark")
        assert len(result) == 384
    
    def test_embed_batch_5(self, benchmark):
        """Benchmark: batch embedding (5 texts)."""
        from fangbridge.utils.embedding import batch_embed
        texts = ["text one", "text two", "text three", "text four", "text five"]
        result = benchmark(batch_embed, texts)
        assert len(result) == 5

class TestBenchmarkMemory:
    def test_memory_store(self, benchmark):
        """Benchmark: memory store operation."""
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        def store():
            return asyncio.run(mem.store("benchmark test memory content"))
        result = benchmark(store)
        assert isinstance(result, str)
    
    def test_memory_search(self, benchmark):
        """Benchmark: memory search operation."""
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        def search():
            return asyncio.run(mem.search("benchmark", top_k=5))
        result = benchmark(search)
        assert isinstance(result, list)

class TestBenchmarkGateway:
    def test_gateway_router_latency(self, benchmark):
        """Benchmark: gateway routing decision (no API call)."""
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        result = benchmark(gw._best_free)
        assert isinstance(result, str)

class TestBenchmarkMath:
    def test_cosine_similarity(self, benchmark):
        """Benchmark: cosine similarity computation."""
        import random
        from fangbridge.utils.math_utils import cosine_similarity
        v1 = [random.random() for _ in range(384)]
        v2 = [random.random() for _ in range(384)]
        result = benchmark(cosine_similarity, v1, v2)
        assert -1.0 <= result <= 1.0
    
    def test_sigmoid(self, benchmark):
        """Benchmark: sigmoid function."""
        from fangbridge.utils.math_utils import sigmoid
        result = benchmark(sigmoid, 1.0)
        assert 0.0 < result < 1.0

@pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
class TestBenchmarkEngram:
    def test_engram_timeline(self, benchmark):
        """Benchmark: engram timeline query."""
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            result = benchmark(e.timeline, limit=5)
            assert isinstance(result, list)
        else:
            pytest.skip("Engram binary not available")
