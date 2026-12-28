import sys, os, pytest
sys.path.insert(0, "src")
class TestEngramMore:
    def test_engram_save_search(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            e.save("test observation", "test content")
            results = e.search("test")
            assert isinstance(results, list)
    
    def test_engram_timeline(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            tl = e.timeline(limit=5)
            assert isinstance(tl, list)
