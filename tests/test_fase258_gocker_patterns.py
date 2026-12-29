"""Fase258: pattern Gocker shadow deterministici locali.

Negativi obbligatori: segreti nel manifest/output, socket Docker,
auto-deploy/apply, preview senza TTL/sintetici o non-loopback,
socket template non-loopback/shell, PSS incompleto mai confrontato,
profilo full microVM locale finta.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from fangbridge import deploy_patterns as dp

ROOT = Path(__file__).resolve().parents[1]
FAKE = "fake-test-value-258-not-a-real-key"


def _manifest(**over: object) -> dict:
    base: dict = {
        "schema": dp.MANIFEST_SCHEMA, "app": "webui", "version": "1.2.0",
        "runtime": "systemd-user", "host": "127.0.0.1", "port": 7878,
        "health_path": "/health", "env_names": ["FB_HOME"],
        "data_class": "internal", "memory_max_mb": 256,
    }
    base.update(over)
    return base


def test_plan_diff_redatto_hash_no_apply() -> None:
    plan = dp.deploy_plan(_manifest(version="1.1.0"), _manifest())
    assert plan["changed_fields"] == ["version"]
    assert plan["apply_allowed"] is False and plan["auto_deploy"] is False
    assert plan["requires_operator_gate"] is True and plan["plan_hash"]
    assert plan["rollback"]["auto_apply"] is False
    assert dp.deploy_plan(_manifest(), _manifest())["noop"] is True
    # deterministico: stesso input, stesso hash
    assert dp.deploy_plan(None, _manifest())["plan_hash"] == \
        dp.deploy_plan(None, _manifest())["plan_hash"]


def test_manifest_segretisocket_autodeploy_rifiutati() -> None:
    with pytest.raises(dp.DeployRefusedError):
        dp.validate_manifest(_manifest(api_key=FAKE))
    with pytest.raises(dp.DeployRefusedError):
        dp.validate_manifest(_manifest(env_names=[f"X={FAKE}"]))
    with pytest.raises(dp.DeployRefusedError):
        dp.validate_manifest(_manifest(
            runtime="systemd-user", note="/var/run/docker.sock"))
    with pytest.raises(dp.DeployRefusedError):
        dp.validate_manifest(_manifest(auto_deploy=True))
    with pytest.raises(dp.DeployRefusedError):
        dp.validate_manifest(_manifest(host="0.0.0.0"))
    with pytest.raises(dp.DeployRefusedError):
        dp.validate_manifest(_manifest(data_class="secret"))
    with pytest.raises(dp.DeployRefusedError):
        dp.validate_manifest(_manifest(runtime="docker"))
    # redazione: mai il valore, solo hash
    red = dp.redact({"token": FAKE, "plain": "ok"})
    assert FAKE not in json.dumps(red) and red["token"]["redacted"] is True


def test_health_rollback_gated() -> None:
    ok = dp.evaluate_health([{"ok": True, "status": 200, "latency_ms": 12}])
    assert ok["verdict"] == "pass"
    bad = dp.evaluate_health(
        [{"ok": True, "status": 200}, {"ok": False, "status": 503}])
    assert bad["verdict"] == "fail"
    slow = dp.evaluate_health(
        [{"ok": True, "status": 200, "latency_ms": 9000}],
        max_latency_ms=1000)
    assert slow["verdict"] == "fail"
    with pytest.raises(dp.DeployRefusedError):
        dp.evaluate_health([])
    rb = dp.rollback_plan(_manifest(version="1.1.0"), _manifest(),
                          health_ok=False)
    assert rb["needed"] is True and rb["to_version"] == "1.1.0"
    assert rb["auto_apply"] is False and rb["destructive"] is False
    assert rb["requires_operator_gate"] is True


def test_preview_ttl_sintetico_loopback() -> None:
    p = dp.preview_plan("webui-pr", 3600, now_epoch=1000)
    assert p["expires_at_epoch"] == 4600 and p["synthetic_data"] is True
    assert p["secrets"] == "esclusi" and p["auto_deploy"] is False
    for kwargs in ({"ttl_s": 0}, {"ttl_s": 999_999},
                   {"ttl_s": 3600, "synthetic": False},
                   {"ttl_s": 3600, "data_class": "internal"},
                   {"ttl_s": 3600, "host": "0.0.0.0"}):
        with pytest.raises(dp.DeployRefusedError):
            dp.preview_plan("webui-pr", **kwargs)  # type: ignore[arg-type]


def test_socket_template_loopback_no_daemon_default() -> None:
    t = dp.socket_activation_template(
        "webui", 7878, "/usr/bin/python3 -m fangbridge.webui")
    assert t["installed"] is False and t["enabled_by_default"] is False
    assert t["daemon_resident"] is False
    assert "ListenStream=127.0.0.1:7878" in t["units"]["webui.socket"]
    assert "NoNewPrivileges=true" in t["units"]["webui.service"]
    assert "0.0.0.0" not in json.dumps(t)
    with pytest.raises(dp.DeployRefusedError):
        dp.socket_activation_template("webui", 7878, "python3 x; rm -rf /")
    with pytest.raises(dp.DeployRefusedError):
        dp.socket_activation_template(
            "webui", 7878, "/usr/bin/curl --unix-socket /var/run/docker.sock")


def test_pss_scenari_completi() -> None:
    r = dp.pss_scenarios({
        "idle": {"panel": 18, "runtime": 0, "app": 0},
        "load": {"panel": 45, "runtime": 160, "app": 828},
        "build": {"panel": 45, "runtime": 160, "app": 828, "build": 500},
    })
    assert r["scenarios"]["load"]["total_mb"] == 1033
    assert r["scenarios"]["build"]["complete"] is True
    inc = dp.pss_scenarios({"idle": {"panel": 45}})
    assert inc["scenarios"]["idle"]["verdict"] == "incomplete-never-compare"
    assert inc["scenarios"]["idle"]["within_budget"] is False
    over = dp.pss_scenarios(
        {"load": {"panel": 45, "runtime": 160, "app": 4000}})
    assert over["scenarios"]["load"]["verdict"] == "over-budget"
    with pytest.raises(dp.DeployRefusedError):
        dp.pss_scenarios({"idle": {"panel": 1, "runtime": 1, "app": 1,
                                   "altro": 1}})


def test_profili_sandbox_dichiarativi() -> None:
    profs = dp.sandbox_profiles()
    assert set(profs["profiles"]) == {"shared", "hybrid", "full"}
    assert profs["docker_socket_anywhere"] is False
    assert profs["profiles"]["full"]["available_on_local_host"] is False
    assert profs["profiles"]["shared"]["isolation"] == "bwrap"
    with pytest.raises(dp.DeployRefusedError):
        dp.validate_sandbox_profile({"docker_socket": True})
    with pytest.raises(dp.DeployRefusedError):
        dp.validate_sandbox_profile({"secret_forward": True})
    with pytest.raises(dp.DeployRefusedError):
        dp.validate_sandbox_profile({"isolation": "microvm-local"})


def test_cli_status_apply_rifiutato_e_catalogo(
        capsys: pytest.CaptureFixture[str]) -> None:
    assert dp.main(["status"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["result"]["installed_gocker"] is False
    assert dp.main(["apply"]) == 2
    assert "auto-deploy" in capsys.readouterr().out
    assert dp.main(["preview", "--name", "x-pr", "--ttl", "0"]) == 2
    capsys.readouterr()
    catalog = json.loads(
        (ROOT / "config/tool-catalog.json").read_text(encoding="utf-8"))
    entry = [e for e in catalog["entries"] if e["id"] == "deploy-patterns"]
    assert len(entry) == 1 and entry[0]["state"] == "shadow"
    assert len(catalog["entries"]) == 128
    components = json.loads(
        (ROOT / "config/component-state.json").read_text(encoding="utf-8"))
    assert len(components["components"]) == 109
    comp = [c for c in components["components"]
            if c["id"] == "deploy-patterns"]
    assert comp and comp[0]["state"] == "shadow"
    cfg = json.loads(
        (ROOT / "config/deploy-patterns.json").read_text(encoding="utf-8"))
    assert cfg["installed_gocker"] is False and cfg["auto_deploy"] is False
    assert (ROOT / "docs/258-gocker-pattern-shadow.md").exists()
