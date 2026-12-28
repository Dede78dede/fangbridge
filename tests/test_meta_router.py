import importlib.util
import uuid
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "fangbridge_meta_router",
    Path(__file__).resolve().parents[1]
    / "mcp-servers/fangbridge_meta_router.py",
)
mr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mr)


def test_pick_tool_unknown_returns_none(monkeypatch):
    # Fase61: nessun fallback primo-tool — server ignoto -> None
    monkeypatch.setattr(mr, "load_registry", lambda: {})
    assert mr._pick_tool("no-such-server-xyz", "anything") is None


def test_pick_tool_rag_query(monkeypatch):
    # Fase61: ramo rag noto raggiungibile — server rag -> rag_query
    monkeypatch.setattr(mr, "load_registry", lambda: {})
    assert mr._pick_tool("fangbridge-rag", "cosa dice la documentazione") == "rag_query"
    assert mr._pick_tool("fangbridge-rag", "indicizza i documenti") == "rag_index"


def test_pick_tool_known_branches_reachable():
    # Fase61: rami noti post-fallback raggiungibili (regressione return None prematuro)
    assert mr._pick_tool("fangbridge-mcv", "debate this") == "fang_debate"
    assert mr._pick_tool("fangbridge-decide", "decidi quale") == "fang_decide"
    assert mr._pick_tool("fangbridge-arxiv", "cerca paper su transformer") == "arxiv_search"


def test_fang_call_gate_deny_before_cache(monkeypatch):
    def deny(server, tool, prompt):
        return {"gate": "deny", "reason": "blocked"}

    def cache_raise(prompt):
        raise AssertionError("cache was consulted before gate")

    monkeypatch.setattr(mr, "_security_gate", deny)
    monkeypatch.setattr(mr, "_cache_get", cache_raise)
    result = mr.fang_call("some prompt")
    assert result == {"gate": "deny", "reason": "blocked"}


def test_fang_shadow_decision_password_secret(monkeypatch):
    monkeypatch.setattr(mr, "call_server", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("call_server must not be called in shadow decision")
    ))
    r = mr.fang_shadow_decision("my password is hunter2")
    assert r["data_class"] == "secret"
    assert r["decision_id"]
    assert uuid.UUID(r["decision_id"])


def test_fang_shadow_decision_public_outcome(monkeypatch):
    monkeypatch.setattr(mr, "call_server", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("call_server must not be called in shadow decision")
    ))
    r = mr.fang_shadow_decision("what is the weather today")
    assert r["data_class"] == "public"
    assert r["outcome"] == "unknown"
