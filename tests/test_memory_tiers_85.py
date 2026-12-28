import sys, os, pytest
sys.path.insert(0, "src")
class TestMemoryTiers85:
    def test_tiers_store_search(self):
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        mem.store_l0("test tier entry", agent="user")
        stats = mem.stats()
        assert stats["l0_raw"] >= 1
    
    def test_tiers_l0_entries(self):
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        entries = mem.get_l0(limit=5)
        assert isinstance(entries, list)
    
    def test_tiers_l1_search(self):
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        results = mem.search_l1("test", limit=3)
        assert isinstance(results, list)
    
    def test_tiers_l2_scenarios(self):
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        entries = mem.get_l2(limit=3)
        assert isinstance(entries, list)
    
    def test_tiers_l3_profile(self):
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        profile = mem.get_profile()
        assert isinstance(profile, dict)
