"""Property-based tests for core modules (v8.0.0)."""
import sys, os, pytest
sys.path.insert(0, "src")
from hypothesis import given, strategies as st, settings, HealthCheck

# ── Math utils ──
class TestPropertyMath:
    @given(st.lists(st.floats(allow_nan=False, allow_infinity=False), min_size=1, max_size=10),
           st.lists(st.floats(allow_nan=False, allow_infinity=False), min_size=1, max_size=10))
    def test_cosine_similarity_in_range(self, v1, v2):
        from fangbridge.utils.math_utils import cosine_similarity
        # Pad to same length
        max_len = max(len(v1), len(v2))
        v1 = v1 + [0.0] * (max_len - len(v1))
        v2 = v2 + [0.0] * (max_len - len(v2))
        import math
        result = cosine_similarity(v1, v2)
        assert -1.0 <= result <= 1.0 or math.isnan(result)

    @given(st.floats(allow_nan=False, allow_infinity=False))
    def test_sigmoid_in_range(self, x):
        from fangbridge.utils.math_utils import sigmoid
        result = sigmoid(x)
        assert 0.0 <= result <= 1.0

class TestPropertyConfig:
    @given(st.text(alphabet=st.characters(blacklist_characters=['{','}','[',']']), min_size=1, max_size=20))
    def test_config_get_default(self, key):
        from fangbridge.utils.config import get
        result = get(key, "fallback_value")
        assert isinstance(result, str)
        assert result == "fallback_value" or key.startswith("FB_")

class TestPropertyMemory:
    @given(st.text(min_size=1, max_size=100))
    def test_memory_store_returns_id(self, content):
        from fangbridge.core.memory import get_memory
        m = get_memory()
        import asyncio
        mid = asyncio.run(m.store(content))
        assert mid is not None

    @given(st.text(min_size=1, max_size=50))
    def test_hybrid_search_returns_list(self, query):
        from fangbridge.core.memory import get_memory
        m = get_memory()
        m.store(query)  # ensure at least one entry
        import asyncio
        results = asyncio.run(m.search(query))
        assert isinstance(results, list)

class TestPropertyEmbedding:
    @given(st.text(min_size=1, max_size=50))
    def test_embed_returns_list(self, text):
        from fangbridge.utils.embedding import embed
        result = embed(text)
        assert isinstance(result, list)
        assert len(result) > 0

    @given(st.text(min_size=1, max_size=30))
    def test_embed_deterministic(self, text):
        from fangbridge.utils.embedding import embed
        v1 = embed(text)
        v2 = embed(text)
        assert list(v1) == list(v2)

class TestPropertyGateway:
    @given(st.text(min_size=1, max_size=30))
    def test_best_free_non_none(self, query):
        from fangbridge.core.gateway import LLMGateway
        gw = LLMGateway()
        provider = gw._best_free()
        assert provider is not None
        assert isinstance(provider, str)
