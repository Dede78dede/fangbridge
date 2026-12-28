import importlib.util, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "mcp-servers"))
from fangbridge_security import PolicyEnforcer
spec=importlib.util.spec_from_file_location("mr", str(__import__("pathlib").Path(__file__).resolve().parents[1] / "mcp-servers" / "fangbridge_meta_router.py"))
mr=importlib.util.module_from_spec(spec); spec.loader.exec_module(mr)

def test_remote_unknown_and_write_without_policy_deny():
    e=PolicyEnforcer(None)
    assert e.check("unknown-server","x","hello",trust_level="remote")["decision"]=="deny"
    assert e.check("fangbridge-shell","run","hello",trust_level="remote")["decision"]=="deny"
    assert e.check("fangbridge-arxiv","arxiv_search","paper",trust_level="remote")["decision"]=="allow"

def test_local_operator_full_access_preserved():
    assert PolicyEnforcer(None).check("unknown","x","hello",trust_level="local")["decision"]=="allow"

def test_fang_llm_gate(monkeypatch):
    monkeypatch.setattr(mr,"_security_gate",lambda *a: {"error":"DENY"})
    assert mr.fang_llm("hello")["error"]=="DENY"
    assert mr.fang_debate("hello")["error"]=="DENY"
    assert mr.fang_recursive("hello")["error"]=="DENY"

def test_call_server_gate_before_dispatch(monkeypatch):
    monkeypatch.setattr(mr,"load_registry",lambda: {"fangbridge-arxiv":{"tools":{}}})
    monkeypatch.setattr(mr,"_pick_tool",lambda *a:"arxiv_search")
    monkeypatch.setattr(mr,"_security_gate",lambda *a: {"error":"DENY"})
    assert mr.call_server("fangbridge-arxiv","paper")["error"]=="DENY"
