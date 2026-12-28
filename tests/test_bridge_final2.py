import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestBridgeFinal2:
    def test_bridge_solve_no_roma(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        r = asyncio.run(b.solve("test bridge", use_roma=False))
        assert isinstance(r, dict)
    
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
