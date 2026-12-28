"""Contratto Fase60 per fangbridge_free_router.py (router stdlib)."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROUTER = ROOT / "mcp-servers" / "fangbridge_free_router.py"


def _load():
    spec = importlib.util.spec_from_file_location("free_router_mod", ROUTER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["free_router_mod"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_list_tools_six_names():
    mod = _load()
    names = [t["name"] for t in mod.TOOLS]
    assert names == [
        "fang_free_chat",
        "fang_free_search",
        "fang_free_docs",
        "fang_free_stt",
        "fang_free_guard",
        "fang_free_health",
    ]


def test_schema_chars_under_3200():
    mod = _load()
    s = json.dumps(mod.TOOLS, ensure_ascii=False)
    assert len(s) < 3200


def test_handler_chat_secret_rejected():
    mod = _load()
    out = mod.handler(
        "fang_free_chat",
        {"alias": "x", "prompt": "SECRET data", "data_class": "public", "max_tokens": 16},
    )
    assert "error" in out
    assert out.get("kind") == "rejected"


def test_handler_stt_internal_rejected():
    mod = _load()
    out = mod.handler("fang_free_stt", {"path": "x.mp3", "data_class": "internal"})
    assert "error" in out
    assert out.get("kind") == "rejected"


def test_search_cache_hit(tmp_path, monkeypatch):
    mod = _load()
    calls = {"n": 0}

    class FakeResult:
        query = "q"
        answer = "ans"
        results = ({"title": "t"},)

    class FakeSTT:
        def search(self, query, *, max_results=5):
            calls["n"] += 1
            return FakeResult()

    fake = FakeSTT()
    monkeypatch.setattr(mod, "_stt", fake)
    monkeypatch.setattr(mod, "_cache", {})

    r1 = mod.search("query", 5)
    r2 = mod.search("query", 5)
    assert r1["hit"] is False
    assert r2["hit"] is True
    assert calls["n"] == 1
