import sys, os, pytest, asyncio
sys.path.insert(0, "src")
class TestBridgeCoverage:
    def test_bridge_init(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        assert b is not None
    
    def test_bridge_status(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        s = b.status()  # status() is synchronous
        assert "components" in s
        assert isinstance(s, dict)
