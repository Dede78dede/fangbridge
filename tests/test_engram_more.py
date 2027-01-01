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


class TestEngramMore:
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_save_search(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            e.save("test observation", "test content")
            results = e.search("test")
            assert isinstance(results, list)
    
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_timeline(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            tl = e.timeline(limit=5)
            assert isinstance(tl, list)
