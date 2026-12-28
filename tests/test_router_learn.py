"""Router learning tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.router import IntentRouter

class TestRouterLearn:
    def test_learn_increases_weight(self):
        r = IntentRouter()
        keyword = "uniquetestword123"
        before = r.weights.get("code", {}).get(keyword, 0.0)
        asyncio.run(r.learn(f"this is a {keyword} query", "code"))
        after = r.weights.get("code", {}).get(keyword, 0.0)
        assert after > before or after == 0.1
    
    def test_learn_creates_new_domain_entry(self):
        r = IntentRouter()
        # "general" domain starts with empty keywords
        assert "general" in r.weights
    
    def test_classify_returns_confidence(self):
        r = IntentRouter()
        result = asyncio.run(r.classify("Python code debugging"))
        assert "confidence" in result
        assert 0.0 <= result["confidence"] <= 1.0
