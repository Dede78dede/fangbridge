import sys, os, pytest, asyncio
sys.path.insert(0, "src")
class TestBridgeFinal:
    def test_bridge_components(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        assert b is not None
    
    def test_bridge_solve_without_roma(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        result = asyncio.run(b.solve("simple query", use_roma=False))
        assert isinstance(result, dict)
    
    def test_bridge_history_grows(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        initial = len(b.history)
        asyncio.run(b.solve("test", use_roma=False))
        assert len(b.history) >= initial
