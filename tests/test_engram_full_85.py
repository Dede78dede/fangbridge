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


class TestEngramFull85:
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_create_search(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            e.save("unique_test_85", "content for coverage 85")
            results = e.search("unique_test_85")
            assert isinstance(results, list)
    
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_timeline_count(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            tl = e.timeline(limit=5)
            assert isinstance(tl, list)
    
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_sync_to_memory(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            result = e.sync_to_memory()
            assert result is not None
    
    def test_engram_available_property(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        assert isinstance(e.available, bool)
