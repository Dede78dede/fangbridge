"""Router learning tests."""
import sys, os, asyncio, pytest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.core.router import IntentRouter

class TestRouterLearn:
    def test_learn_increases_weight(self):
        # Contratto vNext: overlay learned, niente weights/tassonomia locale.
        r = IntentRouter()
        keyword = "uniquetestword123"
        asyncio.run(r.learn(f"this is a {keyword} query", "code"))
        assert r.learned[f"this is a {keyword} query"] == "code"
        result = asyncio.run(r.classify(f"this is a {keyword} query please"))
        assert result["domain"] == "code" and result["reason"] == "learned-overlay"
    
    def test_learn_creates_new_domain_entry(self):
        r = IntentRouter()
        assert "general" in __import__(
            "fangbridge.core.router", fromlist=["DOMAINS"]).DOMAINS
        assert r.weights == {}  # legacy vuoto dichiarato, catalogo unico
    
    def test_classify_returns_confidence(self):
        r = IntentRouter()
        result = asyncio.run(r.classify("Python code debugging"))
        assert "confidence" in result
        assert 0.0 <= result["confidence"] <= 1.0
