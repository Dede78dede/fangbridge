"""Fase177 pacing MCP + Fase178 P1 schema/hook/output/context."""
import importlib.util, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

def _mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod

def test_skill_pacing_prefixed_names():
    s = (ROOT/"skills/fangbridge-metarouter/SKILL.md").read_text()
    assert "mcp_fangbridge-metarouter_fang_" in s
    assert "x**2-1" in s and "execute_tools" in s

def test_compact_envelope_and_titles():
    m = _mod("fang_metarouter177", ROOT/"mcp-servers/fangbridge_metarouter.py")
    out = m._compact({"ok": True, "output": "{\"papers\": [{\"title\": \"A Paper Title Here\", \"abstract\": \"" + "x"*5000})
    assert out["output"]["titles"] == ["A Paper Title Here"]
    r = m.handler("fang_use", {"id": "sympy-local", "data_class": "internal",
                               "operator_ok": True, "args": ["factor", "x**2-1"]})
    assert r["ok"] and r["output"]["result"] == "(x - 1)*(x + 1)"
    assert r["exact_handle"].startswith("sha256:")
    assert len(json.dumps(r)) < 1500

def test_broker_sympy_op_and_plan_validate():
    from fangbridge.capability_atlas import build_atlas, use
    atlas = build_atlas(ROOT)
    r = use(atlas, "sympy-local", root=ROOT, args=["factor", "x**2-1"],
            query="factor x**2-1", arg="factor", data_class="internal",
            operator_ok=True)
    assert r["ok"] and "(x - 1)*(x + 1)" in r["output"]
    plan = json.dumps({"title":"t","objective":"x","data_class":"internal",
        "risks":[],"steps":[{"id":1,"action":"x","files":["a.py"],
        "verify":"y","rollback":"z"}],"approval":{"operator_ok":False}})
    r = use(atlas, "plan-act-structured", root=ROOT, query=plan, arg=plan,
            args=[plan], data_class="internal", operator_ok=True)
    assert "ready_to_act" in r["output"] and "false" in r["output"]

def test_hook_block_budget():
    from fangbridge.capability_atlas import hook_block
    for text in ("elenca tool shadow", "usa wolfram per integrale",
                 "mostra limiti serena", "attiva sympy per questa sessione"):
        block = hook_block(text)
        assert len(block) <= 700, (text, len(block))

def test_subset_profile_and_audit_script():
    prof = json.loads((ROOT/"config/examples/mcp-profiles/coding-subset.json").read_text())
    assert "codebase-memory-subset" in prof["servers"]
    assert (ROOT/"scripts/fang-schema-audit").exists()
    assert (ROOT/"scripts/fang-context-manifest").exists()
    src = (ROOT/"mcp-servers/codebase_memory_subset.py").read_text()
    assert "search_graph" in src and "ALLOWED" in src
