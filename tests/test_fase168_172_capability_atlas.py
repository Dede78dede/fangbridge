"""Fasi168-172 Capability Atlas broker unico."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fangbridge.capability_atlas import (  # noqa: E402
    activate,
    build_atlas,
    chat_intent,
    compact_index,
    deactivate,
    hook_block,
    list_cards,
    plan_activation,
    search_cards,
    set_full_access,
    show_card,
    status,
    use,
)


def _atlas(tmp_path):
    skill = tmp_path / "skills" / "python-testing"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        "---\nname: python-testing\ndescription: pytest testing\n---\n"
        "Use pytest.\n", encoding="utf-8")
    return build_atlas(ROOT, skill_roots=[tmp_path / "skills"])


def test_atlas_counts_cards_index(tmp_path):
    atlas = _atlas(tmp_path)
    counts = atlas["counts"]
    # Conteggi derivati dalle fonti vive: mai letterali stale a ogni
    # nuova capability/componente (CI 2026-12-28: shadow 21 vs 23).
    entries = json.loads((ROOT / "config" / "tool-catalog.json")
                         .read_text(encoding="utf-8"))["entries"]
    components = json.loads((ROOT / "config" / "component-state.json")
                            .read_text(encoding="utf-8"))["components"]
    assert counts["capabilities"] == len(entries)
    assert counts["components"] == len(components)
    assert counts["mcp_catalog_servers"] == 121
    assert counts["mcp_profiles"] == 13
    assert counts["skills"] == 1
    assert counts["providers"] >= 12
    assert counts["capability_states"]["shadow"] == sum(
        1 for e in entries if e.get("state") == "shadow")
    assert sum(counts["capability_states"].values()) == len(entries)
    index = compact_index(atlas, ROOT)
    assert len(index) <= 3600
    assert "fang-capability" in index and "SECRET mai web" in index
    shadow = list_cards(atlas, state="shadow", limit=5)
    assert shadow["total"] > 5 and shadow["next_offset"] == 5
    assert search_cards(atlas, "wolfram matematica")["cards"][0]["id"] == \
        "wolfram-public"
    serena = show_card(atlas, "serena")["card"]
    assert serena["state"] == "blocked" and serena["ram_p95_mb"] == 278
    assert show_card(atlas, "skill:python-testing")["ok"]
    assert show_card(atlas, "provider:openrouter-free")["ok"]
    assert show_card(atlas, "profile:core")["card"]["restart_required"]


def test_activation_scope_full_access_secret_blocked(tmp_path):
    atlas = _atlas(tmp_path)
    state = tmp_path / "session.json"
    # Shadow/opt-in senza operator esplicito: needs gate, nessuna attivazione.
    plan = plan_activation(atlas, "wolfram-public", data_class="public")
    assert plan["decision"] == "needs_operator_ok"
    out = activate(atlas, "wolfram-public", root=ROOT, data_class="public",
                   operator_ok=True, scope="task", state_path=state)
    assert out["ok"] and out["activation"]["scope"] == "task"
    assert oct(state.stat().st_mode)[-3:] == "600"
    # SECRET mai web/free/skill.
    assert plan_activation(atlas, "wolfram-public", data_class="secret",
                           operator_ok=True)["decision"] == "deny"
    assert plan_activation(atlas, "skill:python-testing",
                           data_class="secret",
                           operator_ok=True)["decision"] == "deny"
    # Blocked spiega fallback, mai dispatch.
    blocked = plan_activation(atlas, "serena", data_class="internal",
                              operator_ok=True, full_access=True)
    assert blocked["decision"] == "deny" and blocked["fallback"]
    # Full-access esplicito configurabile, scope sessione dichiarato.
    assert not set_full_access(True, state_path=state)["ok"]
    assert set_full_access(True, scope="session", operator_ok=True,
                           state_path=state)["ok"]
    assert status(atlas, root=ROOT, state_path=state)["session"][
        "full_access"]
    assert deactivate("all", root=ROOT, state_path=state)["ok"]


def test_use_sympy_skill_and_manual(tmp_path):
    atlas = _atlas(tmp_path)
    state = tmp_path / "session.json"
    out = use(atlas, "sympy-local", root=ROOT, query="x+x",
              data_class="internal", operator_ok=True, state_path=state)
    assert out["ok"] and "2*x" in out["output"]
    skill = use(atlas, "skill:python-testing", root=ROOT,
                data_class="internal", operator_ok=True, state_path=state)
    assert skill["ok"] and skill["mechanism"] == "load_single_skill"
    manual = use(atlas, "playwright-public", root=ROOT,
                 data_class="public", operator_ok=True, state_path=state)
    assert manual["decision"] in ("manual_command_only", "used", "deny",
                                  "needs_operator_ok")


def test_mcp_profile_restart_fixture(tmp_path):
    # Root fixture locale: mcp.json/profili reali nel tmp, checkpoint+ritorno.
    root = tmp_path / "repo"
    (root / "config").mkdir(parents=True)
    (root / "mcp-profiles").mkdir()
    for name in ("tool-catalog.json", "component-state.json",
                 "free-pool.toml", "budget-policy.toml",
                 "capability-atlas.toml"):
        (root / "config" / name).write_text(
            (ROOT / "config" / name).read_text(encoding="utf-8"),
            encoding="utf-8")
    core = {"servers": {n: {} for n in
                        ("codebase-memory", "Engram", "fangbridge-contract")}}
    (root / "mcp.json").write_text(json.dumps(core), encoding="utf-8")
    (root / "mcp-catalog.json").write_text(
        json.dumps({"servers": {"extra": {"_status": "opt_in"}}}),
        encoding="utf-8")
    (root / "mcp-profiles" / "core-lite.json").write_text(
        json.dumps(core), encoding="utf-8")
    (root / "mcp-profiles" / "core.json").write_text(
        json.dumps({"servers": {**core["servers"], "extra": {}}}),
        encoding="utf-8")
    atlas = build_atlas(root, include_skills=False)
    state = tmp_path / "session.json"
    needs = activate(atlas, "profile:core", root=root, operator_ok=True,
                     state_path=state)
    assert needs["decision"] == "needs_restart_ack"
    out = activate(atlas, "profile:core", root=root, operator_ok=True,
                   restart_ack=True, scope="session", state_path=state)
    assert out["ok"] and out["restart_required"]
    assert "extra" in json.loads((root / "mcp.json").read_text())["servers"]
    back = deactivate("mcp-profile", root=root, operator_ok=True,
                      restart_ack=True, state_path=state)
    assert back["ok"]
    assert set(json.loads((root / "mcp.json").read_text())["servers"]) == \
        {"codebase-memory", "Engram", "fangbridge-contract"}


def test_chat_intent_hook_catalog_component():
    intent = chat_intent("Elenca shadow, attiva Wolfram per questa sessione, "
                         "hai full access")
    assert intent["scope"] == "session" and intent["full_access"]
    block = hook_block("Mostrami limiti Serena e attiva Wolfram, full access")
    assert "Capability Atlas" in block and len(block) <= 900
    catalog = json.loads((ROOT / "config/tool-catalog.json").read_text())
    entry = {e["id"]: e for e in catalog["entries"]}["capability-atlas"]
    assert entry["state"] == "shadow"
    comps = json.loads((ROOT / "config/component-state.json").read_text())
    comp = {c["id"]: c for c in comps["components"]}["capability-atlas"]
    assert comp["state"] == "shadow"
    instructions = (ROOT / "instructions/fangbridge-core.md").read_text()
    assert "Capability Atlas" in instructions
    assert "attach mid-session non dimostrato" in instructions
