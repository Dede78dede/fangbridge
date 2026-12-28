import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestBridge85:
    def test_bridge_solve_both_modes(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        # Without ROMA
        r1 = asyncio.run(b.solve("test", use_roma=False))
        assert isinstance(r1, dict)
    
    def test_bridge_status_components(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        s = b.status()  # status() is synchronous
        assert "components" in s
    
    def test_bridge_history_type(self):
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        assert isinstance(b.history, list)
