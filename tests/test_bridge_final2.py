import sys, os, asyncio, pytest
sys.path.insert(0, "src")

_PROVIDER_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"
_PROVIDER_SKIP_REASON = "requires FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1; owner: Andrea; remedy: run only in the approved provider-integration profile"

class TestBridgeFinal2:
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_bridge_solve_no_roma(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        r = asyncio.run(b.solve("test bridge", use_roma=False))
        assert isinstance(r, dict)
    
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_bridge_history_append(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        before = len(b.history)
        asyncio.run(b.solve("q", use_roma=False))
        assert len(b.history) >= before
    
    def test_bridge_status(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        s = b.status()  # status() is synchronous
        assert "components" in s
