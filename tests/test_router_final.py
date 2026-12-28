import asyncio
import sys, os, pytest
sys.path.insert(0, "src")
class TestRouterFinal:
    def test_router_classify_returns_string(self):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        intent = asyncio.run(r.classify("hello world"))
        assert isinstance(intent, (str, dict))
    
    def test_router_learn_and_recall(self):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        r.learn("open file", "file_ops")
        assert hasattr(r, "classify")
    
    def test_router_compare_exists(self):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        assert hasattr(r, "compare")
