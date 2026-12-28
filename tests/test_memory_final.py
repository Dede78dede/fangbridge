import sys, os, pytest
sys.path.insert(0, "src")
class TestMemoryFinal:
    def test_memory_has_store(self):
        from fangbridge.core.memory import get_memory
        m = get_memory()
        assert callable(m.store)
        assert callable(m.search)
    
    def test_memory_has_stats(self):
        from fangbridge.core.memory import get_memory
        m = get_memory()
        assert callable(m.stats)
        assert callable(m.consolidate)
    
    def test_memory_has_hybrid_search(self):
        from fangbridge.core.memory import get_memory
        m = get_memory()
        assert callable(m.hybrid_search)
