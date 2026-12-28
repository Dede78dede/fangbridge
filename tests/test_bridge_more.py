import sys, os, pytest, asyncio
sys.path.insert(0, "src")
class TestBridgeMore:
    def test_bridge_solve(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        result = asyncio.run(b.solve("test query", use_roma=False))
        assert isinstance(result, dict)
    
    def test_bridge_history(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        assert isinstance(b.history, list)
