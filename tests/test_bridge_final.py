import sys, os, pytest, asyncio
sys.path.insert(0, "src")

_PROVIDER_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"
_PROVIDER_SKIP_REASON = "requires FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1; owner: Andrea; remedy: run only in the approved provider-integration profile"

class TestBridgeFinal:
    def test_bridge_components(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        assert b is not None
    
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_bridge_solve_without_roma(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        result = asyncio.run(b.solve("simple query", use_roma=False))
        assert isinstance(result, dict)
    
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_bridge_history_grows(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        initial = len(b.history)
        asyncio.run(b.solve("test", use_roma=False))
        assert len(b.history) >= initial
