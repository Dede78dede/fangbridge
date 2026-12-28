"""Advanced Router tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.router import IntentRouter

class TestRouterAdvanced:
    def test_learn_new_keyword(self):
        r = IntentRouter()
        before = r.weights.get("code", {}).get("newterm", 0)
        asyncio.run(r.learn("this is a newterm query", "code"))
        after = r.weights.get("code", {}).get("newterm", 0)
        assert after > before or after == 0.1  # Either learned or default
    
    def test_learn_invalid_domain(self):
        r = IntentRouter()
        # Should not crash on invalid domain
        asyncio.run(r.learn("test query", "nonexistent_domain"))
    
    def test_classify_multi_keyword(self):
        r = IntentRouter()
        result = asyncio.run(r.classify("debug python code bug"))
        assert result["domain"] in ["code", "general"]
    
    def test_compare_different_domains(self):
        r = IntentRouter()
        result = asyncio.run(r.compare("python code", "system RAM check"))
        assert "same_domain" in result
