import sys, os, pytest
sys.path.insert(0, "src")
class TestRouterMore:
    def test_router_exists(self):
        from fangbridge.core.router import IntentRouter
        router = IntentRouter()
        assert router is not None
    
    def test_router_has_classify(self):
        from fangbridge.core.router import IntentRouter
        router = IntentRouter()
        assert hasattr(router, "classify")
        assert hasattr(router, "learn")
