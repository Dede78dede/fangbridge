import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "mcp-servers"))
from fangbridge.mcp_shadow_p3 import (  # noqa: E402
    classify_outcome,
    conformance,
    oauth_gate,
    run_ab,
    skill_digest_gate,
    tasks_gate,
    validate_meta,
)


def rpc(reqs):
    p = subprocess.run(
        [sys.executable, str(ROOT / "mcp-servers/fangbridge_metarouter.py")],
        input="\n".join(json.dumps(r) for r in reqs) + "\n",
        text=True,
        capture_output=True,
        timeout=30,
        cwd=ROOT,
    )
    return [json.loads(x) for x in p.stdout.splitlines() if x.strip()]


def test_conformance_all():
    out = conformance(ROOT)
    assert out["ok"] and out["passed"] == out["total"] == 14
    assert out["promotion"] == "none_shadow_gate_operator"


def test_discover_meta_list_cache():
    meta = {"protocolVersion": "2026-07-28", "clientInfo": {"name": "t", "version": "1"}}
    out = rpc(
        [
            {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": meta}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {"_meta": meta}},
        ]
    )
    assert out[0]["result"]["sessionRequired"] is False
    assert "2026-07-28" in out[0]["result"]["protocolVersions"]
    assert out[1]["result"]["_meta"]["definitionHash"].startswith("sha256:")
    assert len(out[1]["result"]["tools"]) == 5


def test_legacy_fallback_and_unknown_meta():
    out = rpc(
        [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {"_meta": {"protocolVersion": "1999-01-01"}}},
        ]
    )
    assert out[0]["result"]["protocolVersion"] == "2025-11-25"
    assert "error" in out[1]
    assert validate_meta({"protocolVersion": "2025-06-18"})["mode"] == "legacy_fallback"


def test_cancel_mrtr_outcome_unknown():
    out = rpc(
        [
            {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 9}},
            {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "fang_status", "arguments": {}}},
        ]
    )
    assert "outcome_unknown" in out[0]["error"]["message"]
    assert classify_outcome("mrtr") == {
        "event": "mrtr",
        "outcome": "outcome_unknown",
        "retry": False,
        "action": "checkpoint_status_no_blind_retry",
    }


def test_skill_tasks_oauth_gates():
    d = "sha256:" + hashlib.sha256(b"x").hexdigest()
    assert skill_digest_gate("y", d)["decision"] == "blocked_digest_mismatch"
    assert skill_digest_gate("x", d, hooks=True)["decision"] == "needs_operator_ok"
    assert not tasks_gate({})["ok"] and tasks_gate({"tasks": {}})["ok"]
    cfg = {"issuer": "https://id.example", "client_id_metadata_url": "https://c.example/meta"}
    assert oauth_gate(cfg)["ok"] and not oauth_gate(cfg, source="plugin")["ok"]
    assert not oauth_gate({**cfg, "issuer": "http://id.example"})["ok"]


def test_ab_protocol_declared():
    out = run_ab(ROOT)
    assert out["legacy"]["errors"] == out["stateless"]["errors"] == 0
    assert out["delta_turns"] == -1 and out["critical"] == 0
    assert out["rollback"] == "legacy initialize/core-lite"


def test_catalog_component_shadow():
    cat = json.loads((ROOT / "config/tool-catalog.json").read_text())
    comp = json.loads((ROOT / "config/component-state.json").read_text())
    assert len(cat["entries"]) == 90 and len(comp["components"]) == 71
    e = [x for x in cat["entries"] if x["id"] == "mcp-shadow-p3"][0]
    assert e["state"] == "shadow" and e["doc"] == "docs/183-p3-mcp-shadow.md"
