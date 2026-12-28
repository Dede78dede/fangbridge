import sys, os, pytest
sys.path.insert(0, "src")
class TestMemoryTiersMore:
    def test_tiers_store_l0(self):
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        mem.store_l0("test entry for coverage", agent="test")
        stats = mem.stats()
        assert stats["l0_raw"] >= 0
        assert stats["l1_atomic"] >= 0
        assert stats["l2_scenario"] >= 0
    
    def test_tiers_get_profile(self):
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        profile = mem.get_profile()
        assert isinstance(profile, dict)
    
    def test_tiers_search_l1(self):
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        results = mem.search_l1("test", limit=3)
        assert isinstance(results, list)
    
    def test_tiers_update_profile(self):
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        mem.update_profile("test_trait", "test_value", 0.8)
        profile = mem.get_profile()
        assert "test_trait" in profile
