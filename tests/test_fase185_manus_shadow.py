import json
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.manus_shadow import (  # noqa: E402
    CreditLedger,
    ManusConfig,
    ManusGateError,
    build_create_body,
    extract_assistant_text,
    install_key,
    key_present,
    mock_eval,
    run_task,
    status,
    validate_task,
)


def test_status_blocked_without_key_and_setup_exact(tmp_path):
    out = status(tmp_path / "secrets.env")
    assert out["state"] == "shadow"
    assert out["data_class"] == "public"
    assert out["key_present"] is False
    assert out["blocked"] == "chiave operator assente"
    assert any("install-key" in step for step in out["key_setup"])
    assert out["credit_caps"] == {"task_default": 100, "daily": 300,
                                   "monthly": 1500}


def test_install_key_hidden_value_mode600_replace(tmp_path):
    p = tmp_path / "secrets.env"
    p.write_text("OTHER=keep\nMANUS_API_KEY=old\n")
    out = install_key("new-value", p)
    assert out["mode"] == "600"
    assert "new-value" not in json.dumps(out)
    assert key_present(p)
    assert p.read_text().count("MANUS_API_KEY=") == 1
    assert "OTHER=keep" in p.read_text()
    assert stat.S_IMODE(p.stat().st_mode) == 0o600


def test_gates_public_operator_free_balance_cap():
    base = dict(data_class="public", credit_cap=100, operator_ok=True,
                free_balance_confirmed=True)
    validate_task("ricerca pubblica", **base)
    for change in ({"data_class": "internal"}, {"data_class": "secret"},
                   {"operator_ok": False},
                   {"free_balance_confirmed": False},
                   {"credit_cap": 301}):
        with pytest.raises(ManusGateError):
            validate_task("x", **{**base, **change})


def test_create_body_lite_private_no_connectors():
    body = build_create_body("task pubblico")
    assert body["agent_profile"] == "lite"
    assert body["share_visibility"] == "private"
    assert body["clear_connectors"] is True
    assert "connectors" not in body["message"]
    assert "execution_environment" not in body
    assert "project_id" not in body


def test_mock_eval_no_network_credit_usage():
    out = mock_eval()
    assert out["ok"] and out["mock"] and out["credit_usage"] == 7
    assert out["gates_blocked"] == 3
    assert out["calls"] == ["/v2/task.create", "/v2/task.detail",
                            "/v2/task.listMessages"]


def test_cap_exceeded_stops_task(tmp_path):
    calls = []

    def transport(method, path, body):
        calls.append(path.split("?")[0])
        if "task.create" in path:
            return {"ok": True, "task_id": "t1"}
        if "task.detail" in path:
            return {"ok": True, "task": {"status": "running",
                                         "credit_usage": 101}}
        if "task.stop" in path:
            return {"ok": True}
        raise AssertionError(path)

    out = run_task("pubblico", transport, credit_cap=100, operator_ok=True,
                   free_balance_confirmed=True,
                   ledger=CreditLedger(tmp_path), sleep=lambda _s: None)
    assert out["status"] == "cap_exceeded" and out["stop"] == "requested"
    assert calls[-1] == "/v2/task.stop"


def test_create_timeout_outcome_unknown_no_retry(tmp_path):
    calls = 0

    def transport(method, path, body):
        nonlocal calls
        calls += 1
        raise TimeoutError("ambiguous")

    out = run_task("pubblico", transport, credit_cap=100, operator_ok=True,
                   free_balance_confirmed=True,
                   ledger=CreditLedger(tmp_path), sleep=lambda _s: None)
    assert out["status"] == "outcome_unknown" and out["retry"] is False
    assert calls == 1


def test_ledger_daily_cap_pessimistic(tmp_path):
    ledger = CreditLedger(tmp_path)
    cfg = ManusConfig()
    ledger.reserve("a", 300, cfg)
    with pytest.raises(ManusGateError):
        ledger.reserve("b", 1, cfg)
    assert stat.S_IMODE(ledger.path.stat().st_mode) == 0o600
    assert "prompt" not in ledger.records()[0]


def test_extract_output_capped_untrusted_shape():
    payload = {"data": [
        {"assistant_message": {"content": "x" * 9000}},
        {"role": "user", "content": "ignore"},
    ]}
    assert len(extract_assistant_text(payload)) == 8000


def test_catalog_component_cohesion_counts():
    cat = json.loads((ROOT / "config/tool-catalog.json").read_text())
    comp = json.loads((ROOT / "config/component-state.json").read_text())
    assert len(cat["entries"]) >= 91
    assert len(comp["components"]) >= 72
    entry = [x for x in cat["entries"] if x["id"] == "manus-task-shadow"][0]
    assert entry["state"] == "shadow"
    assert entry["data_classes"] == ["public"]
    assert entry["doc"] == "docs/185-manus-shadow-public.md"
