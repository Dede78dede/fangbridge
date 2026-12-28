import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestMemory85:
    def test_memory_store(self):
        from fangbridge.core.memory import get_memory
        m = get_memory()
        mid = m.store("coverage test")
        assert mid is not None
        pass
    
    def test_memory_consolidate(self):
        from fangbridge.core.memory import get_memory
        m = get_memory()
        result = m.consolidate()
        assert result is not None
    
    def test_memory_hybrid_search(self):
        from fangbridge.core.memory import get_memory
        m = get_memory()
        results = asyncio.run(m.hybrid_search("test", top_k=3))
        assert isinstance(results, list)
    
    def test_memory_decay(self):
        from fangbridge.core.memory import get_memory
        m = get_memory()
        result = m.decay()
        assert result is not None
