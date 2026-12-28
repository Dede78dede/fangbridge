"""Fase182 P2 card v2 + skill precision/conflict shadow."""
import json
import sqlite3
from pathlib import Path

from fangbridge.capability_atlas import build_atlas, show_card
from fangbridge.cohesion_check import check
from fangbridge.p2_card_skill import (
    FREQUENT,
    definition_hash,
    evaluate_selection,
    load_dataset,
    outcome_stats,
    skill_conflicts,
)
from fangbridge.skill_registry import SkillManifest

ROOT = Path(__file__).resolve().parents[1]


def test_card_v2_frequent_fields_budget_hash_protocol():
    atlas = build_atlas(ROOT, include_skills=False)
    by_id = {c["id"]: c for c in atlas["cards"]}
    for cid in FREQUENT:
        v2 = by_id[cid]["card_v2"]
        assert v2["frequent12"] is True
        assert v2["examples"] and v2["anti_use"] and v2["failure_modes"]
        assert v2["fallback"] and v2["definition_hash"]
        assert v2["protocol"] and "profile_refs" in v2
        assert v2["approx_tokens"] <= 300, (cid, v2["approx_tokens"])
    wolfram = by_id["wolfram-public"]["card_v2"]
    assert "INTERNAL/SECRET" in wolfram["anti_use"]
    assert "sympy-local" in wolfram["fallback"]
    assert definition_hash(by_id["sympy-local"]) == \
        by_id["sympy-local"]["card_v2"]["definition_hash"]


def test_mcp_card_protocol_rugpull_apps_oauth_not_assumed():
    atlas = build_atlas(ROOT, include_skills=False)
    mcp = next(c for c in atlas["cards"] if c["kind"] == "mcp")
    v2 = mcp["card_v2"]
    assert "blocked_rugpull" in " ".join(v2["failure_modes"])
    assert "Apps UI TUI non promessa" in v2["protocol"]
    assert "OAuth plugin non assunto" in v2["protocol"]


def test_p95_unknown_then_real_ledger(tmp_path):
    assert outcome_stats(tmp_path / "absent.sqlite3")["p95_latency_ms"] == "UNKNOWN"
    db = tmp_path / "outcome.sqlite3"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE outcomes(ts REAL,latency_ms REAL,"
                "cache_miss INTEGER,critical INTEGER)")
    con.executemany("INSERT INTO outcomes VALUES(?,?,?,0)",
                    [(2000000000, float(i * 100), i) for i in range(1, 21)])
    con.commit()
    con.close()
    stats = outcome_stats(db)
    assert stats["n"] == 20 and stats["p95_latency_ms"] == 1900.0
    assert stats["decay"] in ("fresh", "stale_proposta_revisione")


def test_selection_ab_dataset_gate_declared_origins():
    cases = load_dataset()
    assert len(cases) == 36
    assert {c["origin"] for c in cases} == {"real_task_rephrased", "synthetic"}
    atlas = build_atlas(ROOT, include_skills=False)
    result = evaluate_selection(atlas["cards"], cases)
    assert result["gate_precision_recall_non_inferior"] is True
    assert result["v2"]["recall_at_3"] >= result["v1"]["recall_at_3"]
    assert result["promotion"].startswith("none_shadow")


def _manifest(sid, tags):
    return SkillManifest(id=sid, name=sid, description=sid, path="/x",
                         version="1", sha256=sid, provenance="local",
                         tags=tuple(tags), trusted=True)


def test_skill_conflict_escalates_max_one():
    out = skill_conflicts([
        _manifest("a", ["python", "testing", "pytest", "unit"]),
        _manifest("b", ["python", "testing", "pytest", "unit"]),
        _manifest("c", ["music", "midi", "scale"]),
    ])
    assert out["conflict_pairs"] == 1
    assert out["top"][0]["decision"] == "escalate_operator_o_cli_canonica"
    assert out["top"][0]["load"] == "max1"


def test_catalog_component_doc182_cohesion():
    catalog = json.loads((ROOT / "config/tool-catalog.json").read_text())
    entry = next(e for e in catalog["entries"] if e["id"] == "p2-card-skill")
    assert entry["state"] == "shadow" and entry["doc"] == \
        "docs/182-p2-card-skill.md"
    state = json.loads((ROOT / "config/component-state.json").read_text())
    comp = next(c for c in state["components"] if c["id"] == "p2-card-skill")
    assert comp["state"] == "shadow"
    assert (ROOT / "docs/182-p2-card-skill.md").exists()
    assert check(ROOT)["findings"] == []
    shown = show_card(build_atlas(ROOT, include_skills=False), "p2-card-skill")
    assert shown["ok"] and shown["card"]["card_v2"]["examples"]
