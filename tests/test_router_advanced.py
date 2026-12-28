"""Advanced Router tests."""
import sys, os, asyncio, pytest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.core.router import IntentRouter

class TestRouterAdvanced:
    def test_learn_new_keyword(self):
        r = IntentRouter()
        asyncio.run(r.learn("this is a newterm query", "code"))
        assert r.learned["this is a newterm query"] == "code"
    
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
