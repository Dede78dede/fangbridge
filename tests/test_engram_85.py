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


class TestEngram85:
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_full_cycle(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            e.save("cycle test", "engram content for coverage")
            results = e.search("cycle")
            assert isinstance(results, list)
            tl = e.timeline(limit=3)
            assert isinstance(tl, list)
    
    def test_engram_not_available_graceful(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        # Even if not available, methods should return gracefully
        if not e.available:
            result = e.search("test")
            assert isinstance(result, list)
    
    def test_engram_sync_stubs(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        assert callable(e.sync_to_memory)
        assert callable(e.sync_from_memory)
