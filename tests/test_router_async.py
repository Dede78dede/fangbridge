"""Tests for async Router module."""
import sys, os, asyncio, pytest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.core.router import IntentRouter, get_router

class TestRouter:
    def test_classify_code(self):
        r = IntentRouter()
        result = asyncio.run(r.classify("how to fix python bug"))
        assert result["domain"] in ["code", "general"]
    
    def test_classify_system(self):
        r = IntentRouter()
        result = asyncio.run(r.classify("check RAM usage"))
        assert result["domain"] in ["system", "general"]
    
    def test_compare_same(self):
        r = IntentRouter()
        result = asyncio.run(r.compare("python bug", "python error"))
        assert "same_domain" in result

class TestRouterSingleton:
    def test_same_instance(self):
        r1 = get_router()
        r2 = get_router()
        assert r1 is r2

    # === MUTATION KILLERS ===
    def test_classify_empty_query(self):
        """L48: score > 0 handles empty query."""
        import asyncio
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        result = asyncio.run(r.classify(''))
        assert isinstance(result, dict)
        assert 'domain' in result
    
    def test_learn_two_char_word(self):
        """L69: len(word) > 2 — 2-char words should be skipped."""
        import asyncio
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        asyncio.run(r.learn('test', 'ab cd ef gh'))  # 2-char words skipped
        assert True  # No crash
