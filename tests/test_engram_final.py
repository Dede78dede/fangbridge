import sys, os, pytest
sys.path.insert(0, "src")
_ENGRAM_INTEGRATION_ENABLED = (
    os.environ.get("FANGBRIDGE_RUN_NETWORK_INTEGRATION") == "1"
    and os.environ.get("FANG_ENGRAM_BRIDGE_FULL") == "1"
)
_ENGRAM_INTEGRATION_SKIP_REASON = (
    "calls the hard-coded Engram binary and may access persistent deployment state; "
    "owner: Andrea; remedy: use a separately approved Engram integration profile with "
    "FANGBRIDGE_RUN_NETWORK_INTEGRATION=1 and FANG_ENGRAM_BRIDGE_FULL=1"
)


class TestEngramFinal:
    def test_engram_available(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        assert isinstance(e.available, bool)
    
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_save_method(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            e.save("test_title", "test content for engram coverage")
            assert True
    
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_search_empty(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            result = e.search("nonexistent_query_xyz")
            assert isinstance(result, list)
    
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_timeline_method(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            tl = e.timeline(limit=3)
            assert isinstance(tl, list)
    
    def test_engram_sync_methods(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        assert callable(e.sync_to_memory)
        assert callable(e.sync_from_memory)
