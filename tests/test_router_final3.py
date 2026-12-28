import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestRouterFinal3:
    def test_router_classify_returns_dict(self):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        intent = asyncio.run(r.classify("help me with math"))
        assert isinstance(intent, dict)
        assert "domain" in intent
    
    def test_router_learn_new_intent(self):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        asyncio.run(r.learn("send email to john", "factual"))
        assert r.learned["send email to john"] == "factual"
        assert hasattr(r, "classify")
    
    def test_router_compare_similar(self):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        score = asyncio.run(r.compare("hello world", "hello there"))
        assert isinstance(score, (float, int, dict))
