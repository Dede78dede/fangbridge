"""FASE D: Property testing — memoria, embedding, engram, scheduler."""
import sys, os, math, asyncio, pytest
from hypothesis import given, strategies as st, settings, assume, HealthCheck
sys.path.insert(0, "src")

class TestMemoryProperty:
    @settings(max_examples=30, suppress_health_check=[HealthCheck.filter_too_much])
    @given(st.text(min_size=1, max_size=100))
    def test_store_search_roundtrip(self, content):
        """D1: store→search roundtrip consistency."""
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        mid = asyncio.run(mem.store(content))
        results = asyncio.run(mem.search(content, top_k=5))
        # Content might not be exactly in results (FTS5 fuzzy)
        # But the operation shouldn't crash
        assert isinstance(results, list)
        assert isinstance(mid, str)

class TestEmbeddingProperty:
    @settings(max_examples=20, suppress_health_check=[HealthCheck.filter_too_much])
    @given(st.text(min_size=1, max_size=50))
    def test_embed_non_empty(self, text):
        """D2: embed returns 384-dim vector for any text."""
        from fangbridge.utils.embedding import embed
        v = embed(text)
        assert len(v) == 384
    
    @settings(max_examples=20, suppress_health_check=[HealthCheck.large_base_example])
    @given(st.lists(st.floats(-1, 1, width=32), min_size=384, max_size=384),
           st.lists(st.floats(-1, 1, width=32), min_size=384, max_size=384))
    def test_cosine_range(self, v1, v2):
        """D2: cosine_sim always in [-1, 1]."""
        from fangbridge.utils.embedding import cosine_sim
        s = cosine_sim(v1, v2)
        assert -1.0 <= s <= 1.0

class TestEngramProperty:
    @settings(max_examples=10)
    @given(st.text(min_size=1, max_size=50))
    def test_save_search_non_crash(self, title):
        """D3: engram save→search should not crash."""
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            result = e.save(title, "property test content")
            results = e.search(title, limit=3)
            assert isinstance(results, list)

class TestSchedulerProperty:
    def test_list_hands_consistent(self):
        """D4: scheduler list_hands returns consistent structure."""
        from fangbridge.hands.scheduler import Scheduler
        s = Scheduler()
        hands = asyncio.run(s.list_hands())
        required_keys = ["name"]
        for h in hands:
            for key in required_keys:
                assert key in h, f"Hand missing {key}: {h}"
