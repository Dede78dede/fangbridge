import sys, os, pytest
sys.path.insert(0, "src")
class TestWikillm85:
    def test_wikillm_init(self):
        from fangbridge.core.wikillm import WikiLLM
        w = WikiLLM()
        assert w is not None
    
    def test_wikillm_search(self):
        from fangbridge.core.wikillm import WikiLLM
        w = WikiLLM()
        results = w.search("test")
        assert isinstance(results, list)
    
    def test_wikillm_list(self):
        from fangbridge.core.wikillm import WikiLLM
        w = WikiLLM()
        entries = w.list_all()
        assert isinstance(entries, list)
    
    def test_wikillm_stats(self):
        from fangbridge.core.wikillm import WikiLLM
        w = WikiLLM()
        stats = w.stats()
        assert isinstance(stats, dict)
