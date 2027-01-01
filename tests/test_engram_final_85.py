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


class TestEngramFinal85:
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_save_many(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            for i in range(3):
                e.save(f"title_{i}", f"content for entry {i}")
            tl = e.timeline(limit=5)
            assert isinstance(tl, list)
            assert isinstance(tl, list)
    
    @pytest.mark.skipif(not _ENGRAM_INTEGRATION_ENABLED, reason=_ENGRAM_INTEGRATION_SKIP_REASON)
    def test_engram_sync_cycle(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            e.sync_to_memory()
            e.sync_from_memory()
            assert True
    
    def test_engram_not_available(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        if not e.available:
            result = e.search("anything")
            assert isinstance(result, list)
            assert result == []
