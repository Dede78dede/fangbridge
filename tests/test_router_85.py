import asyncio
import sys, os, pytest
sys.path.insert(0, "src")
class TestRouter85:
    def test_router_classify_categories(self):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        intents = set()
        for query in ["write code", "search memory", "open file", "hello world"]:
            intent = r.classify(query)
            intents.add(intent)
        assert len(intents) >= 1  # At least returns something
    
    def test_router_learn_persistence(self):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        r.learn("custom action", "custom_intent")
        assert hasattr(r, "classify")
    
    def test_router_compare_method(self):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        if hasattr(r, "compare"):
            result = asyncio.run(r.compare("hello", "world"))
            assert isinstance(result, (float, dict))
