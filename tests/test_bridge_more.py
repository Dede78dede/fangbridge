import sys, os, pytest, asyncio
sys.path.insert(0, "src")

_PROVIDER_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"
_PROVIDER_SKIP_REASON = "requires FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1; owner: Andrea; remedy: run only in the approved provider-integration profile"

class TestBridgeMore:
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_bridge_solve(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        result = asyncio.run(b.solve("test query", use_roma=False))
        assert isinstance(result, dict)
    
    def test_bridge_history(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        assert isinstance(b.history, list)
