"""Fase260 Batch D: sentinel/code_agent gated/inert negatives.

No real destructive action runs here: subprocess/kill/rmtree are
mocked and recorded, filesystem effects happen only under tmp_path.
"""
import json
import os
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-servers"))

import fangbridge_code_agent as code_agent  # noqa: E402
import fangbridge_sentinel as sentinel  # noqa: E402


def _record(monkeypatch, obj, name, result=None):
    calls = []

    def fake(*args, **kwargs):
        calls.append((args, kwargs))
        return result

    monkeypatch.setattr(obj, name, fake)
    return calls


# ------------------------------------------------------------- sentinel
def test_network_recover_inert_and_invalid_execute_nothing(monkeypatch):
    runs = _record(monkeypatch, sentinel, "_run_fixed")
    monkeypatch.setattr(sentinel, "_ping_online", lambda: False)
    for args in ({}, {"operator_ok": False,
                      "plan": ["restart_networkmanager"]},
                 {"plan": ["renew_dhcp"], "interface": "wlan0"}):
        out = sentinel.network_recover(args)
        assert out["status"] == "gated_inert"
        assert out["executed"] is False
    for args in ({"operator_ok": "true",
                  "plan": ["restart_networkmanager"]},
                 {"operator_ok": True, "plan": ["restart_networkmanager",
                                               "rm_rf"]},
                 {"operator_ok": True, "plan": []},
                 {"operator_ok": True,
                  "plan": ["restart_networkmanager",
                           "restart_networkmanager"]},
                 {"operator_ok": True,
                  "plan": ["restart_networkmanager"],
                  "shell": "id"},
                 {"operator_ok": True, "plan": ["renew_dhcp"],
                  "interface": "wlan0;id"},
                 {"operator_ok": True, "plan": ["renew_dhcp"],
                  "interface": "--help"}):
        out = sentinel.network_recover(args)
        assert "error" in out and out["executed"] is False, args
    assert runs == []  # nothing executed in any branch


def test_autoheal_inert_invalid_and_not_triggered(monkeypatch):
    monkeypatch.setattr(sentinel, "sentinel_scan", lambda: {
        "errors": 0, "warnings": 0, "anomalies": [], "diagnostics": {}})
    monkeypatch.setattr(sentinel, "_stale_mcp_pids", lambda: [])
    helpers = []
    for name in ("_delete_old_logs", "_clean_pycache",
                 "_compact_engram", "_kill_stale_mcp"):
        helpers.append(_record(monkeypatch, sentinel, name, {}))
    out = sentinel.sentinel_autoheal({})
    assert out["status"] == "gated_inert" and out["executed"] is False
    assert out["retired"] == ["docker_prune", "ollama_restart"]
    for args in ({"operator_ok": True, "plan": ["docker_prune"]},
                 {"operator_ok": 1, "plan": ["delete_old_logs"]},
                 {"operator_ok": True, "plan": "delete_old_logs"}):
        out = sentinel.sentinel_autoheal(args)
        assert "error" in out and out["executed"] is False, args
    # Gated but not triggered by the scan: skipped, never executed.
    out = sentinel.sentinel_autoheal(
        {"operator_ok": True, "plan": ["delete_old_logs",
                                     "kill_stale_mcp"]})
    assert out["executed"] is True
    assert all(a.get("skipped") == "not_triggered"
               for a in out["actions"])
    assert all(calls == [] for calls in helpers)


def test_kill_stale_only_revalidated_own_pids(monkeypatch):
    kills = _record(monkeypatch, sentinel.os, "kill")
    monkeypatch.setattr(sentinel, "_stale_mcp_pids", lambda: [])
    out = sentinel._kill_stale_mcp([1, 999999])
    assert out["killed"] == [] and kills == []


def test_auto_restore_never_auto_restores(monkeypatch):
    monkeypatch.setattr(sentinel, "sentinel_scan", lambda: {
        "errors": 999, "warnings": 0, "anomalies": ["x"],
        "diagnostics": {}})
    out = sentinel.auto_restore_on_error()
    assert out["status"] == "gated_inert" and out["executed"] is False


def _backup_tree(tmp_path, entries=("config.toml",)):
    backups = tmp_path / "data" / "backups"
    backup_dir = backups / "settings_20260101-000000"
    backup_dir.mkdir(parents=True)
    for name in entries:
        (backup_dir / name).write_text(f"from-backup {name}\n")
    (backup_dir / "index.json").write_text(json.dumps(
        {"ts": "20260101-000000",
         "files": [{"file": n} for n in entries
                   if n != "index.json"]}))
    return backup_dir


def test_rollback_inert_invalid_traversal_and_unknown(monkeypatch,
                                                      tmp_path):
    monkeypatch.setattr(sentinel, "BASE_DIR", tmp_path)
    _backup_tree(tmp_path)
    for args in ({}, {"operator_ok": False, "plan": ["config.toml"]}):
        out = sentinel.rollback_settings(args)
        assert out["status"] == "gated_inert"
        assert out["executed"] is False
    assert not (tmp_path / "config.toml").exists()
    for args in ({"operator_ok": True, "plan": ["../config.toml"]},
                 {"operator_ok": True, "plan": ["secrets.env"]},
                 {"operator_ok": True, "plan": ["config.toml"],
                  "backup_dir": "../../settings_20260101-000000"},
                 {"operator_ok": True, "plan": ["config.toml"],
                  "backup_dir": "/etc/settings_20260101-000000"},
                 {"operator_ok": True, "plan": ["mcp.json"]}):
        out = sentinel.rollback_settings(args)
        assert "error" in out and out["executed"] is False, args
    assert not (tmp_path / "config.toml").exists()


def test_rollback_symlink_and_unknown_entries_refused(monkeypatch,
                                                       tmp_path):
    monkeypatch.setattr(sentinel, "BASE_DIR", tmp_path)
    backup_dir = _backup_tree(tmp_path, entries=("config.toml",
                                                 "evil.py"))
    out = sentinel.rollback_settings(
        {"operator_ok": True, "plan": ["config.toml"]})
    assert "error" in out and out["executed"] is False
    (backup_dir / "evil.py").unlink()
    (backup_dir / "config.toml").unlink()
    outside = tmp_path / "outside.toml"
    outside.write_text("outside\n")
    (backup_dir / "config.toml").symlink_to(outside)
    out = sentinel.rollback_settings(
        {"operator_ok": True, "plan": ["config.toml"]})
    assert "error" in out and out["executed"] is False
    assert not (tmp_path / "config.toml").exists()


def test_rollback_gated_tmp_only_with_pre_backup(monkeypatch, tmp_path):
    monkeypatch.setattr(sentinel, "BASE_DIR", tmp_path)
    _backup_tree(tmp_path)
    (tmp_path / "config.toml").write_text("current\n")
    out = sentinel.rollback_settings(
        {"operator_ok": True, "plan": ["config.toml"]})
    assert out["executed"] is True and out["files"] == ["config.toml"]
    assert (tmp_path / "config.toml").read_text() == \
        "from-backup config.toml\n"
    pre = Path(out["pre_rollback_backup"])
    assert (pre / "config.toml").read_text() == "current\n"
    assert stat.S_IMODE(pre.stat().st_mode) == 0o700
    assert stat.S_IMODE((pre / "config.toml").stat().st_mode) == 0o600


def test_backup_settings_allowlist_and_modes(monkeypatch, tmp_path):
    monkeypatch.setattr(sentinel, "BASE_DIR", tmp_path)
    (tmp_path / "config.toml").write_text("x\n")
    (tmp_path / "secrets.env").write_text("never\n")
    out = sentinel.backup_settings()
    backup_dir = Path(out["backup_dir"])
    assert out["files"] == 1 and not (backup_dir / "secrets.env").exists()
    assert stat.S_IMODE(backup_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE((backup_dir / "config.toml").stat()
                         .st_mode) == 0o600


def test_ollama_probe_opener_no_proxy_no_redirect(monkeypatch):
    seen = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, _n):
            return json.dumps({"models": [{}, {}]}).encode()

    class FakeOpener:
        def open(self, req, timeout=None):
            seen["url"] = req.full_url
            return FakeResponse()

    def fake_build_opener(*handlers):
        seen["handlers"] = handlers
        return FakeOpener()

    monkeypatch.setattr(sentinel.urllib.request, "build_opener",
                        fake_build_opener)
    assert sentinel._ollama_models() == 2
    assert seen["url"] == "http://127.0.0.1:11434/api/tags"
    proxies = [h for h in seen["handlers"]
               if isinstance(h, sentinel.urllib.request.ProxyHandler)]
    assert proxies and proxies[0].proxies == {}
    assert any(isinstance(h, sentinel._NoRedirect)
               for h in seen["handlers"])


# ----------------------------------------------------------- code agent
def test_self_repair_retired_inert(monkeypatch):
    names = [t[0] for t in code_agent.TOOLS]
    assert "code_self_repair" not in names
    runs = _record(monkeypatch, code_agent.subprocess, "run")
    out = code_agent.self_repair("x.py", "rm -rf /; pytest")
    assert out["executed"] is False and out["fixed"] is False
    resp = code_agent.handle({"method": "tools/call", "id": 1,
                              "params": {"name": "code_self_repair",
                                         "arguments": {
                                             "filepath": "x.py",
                                             "test_command": "id"}}})
    text = resp["result"]["content"][0]["text"]
    assert json.loads(text)["executed"] is False
    assert runs == []


def test_code_path_allowlist_traversal_sensitive_symlink(monkeypatch,
                                                          tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    monkeypatch.setattr(code_agent, "BASE_DIR", root)
    (root / "ok.py").write_text("def f():\n    return 1\n")
    assert "passed" in code_agent.gate_check("ok.py")
    (root / ".env").write_text("X=1\n")
    (root / "secrets").mkdir()
    (root / "secrets" / "innocuous.py").write_text("x = 1\n")
    (root / "my_token_notes.py").write_text("x = 1\n")
    (root / "key.pem").write_text("x\n")
    outside = tmp_path / "outside.py"
    outside.write_text("x = 1\n")
    (root / "link.py").symlink_to(outside)
    for bad in ("../outside.py", str(outside), ".env",
                "secrets/innocuous.py", "my_token_notes.py", "key.pem",
                "link.py", "/etc/passwd", "ok.py\x00", "", None, 42,
                "missing.py", "ok.py\nid"):
        assert "error" in code_agent.gate_check(bad), bad
        assert "error" in code_agent.semantic_index(bad), bad


def test_review_deterministic_by_default_no_gateway(monkeypatch,
                                                     tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    monkeypatch.setattr(code_agent, "BASE_DIR", root)
    (root / "ok.py").write_text("def f():\n    return 1\n")
    calls = _record(monkeypatch, code_agent, "_gateway_call", {})
    out = code_agent.full_review("ok.py")
    assert out["passed"] is True
    assert "not requested" in out["ai_review"]["summary"]
    assert calls == []  # no code leaves the process by default
    assert "error" in code_agent.full_review("ok.py", include_ai="yes")
    assert calls == []


def test_symbol_and_code_text_injection_caps():
    for bad in ("x;id", "x()", "a b", "", None, 42, "9x", "x" * 200):
        assert "error" in code_agent.find_references("ok.py", bad), bad
    assert "error" in code_agent.scan_codeguard(None)
    assert "error" in code_agent.scan_codeguard("x" * 200_001)
    assert "error" in code_agent.semantic_chunks("x", max_chunk=1)
    assert code_agent.gate_decision(
        {"issues": [{"severity": "critical"}]})["allowed"] is False
    assert code_agent.gate_decision("not json")["allowed"] is False
    assert code_agent.gate_decision({"passed": False})["allowed"] \
        is False


def test_static_no_shell_no_escalation_no_secret_env():
    for name in ("fangbridge_sentinel.py", "fangbridge_code_agent.py"):
        src = (ROOT / "mcp-servers" / name).read_text()
        assert "shell=True" not in src
        assert "os.system" not in src and "os.popen" not in src
        assert "mypy: ignore-errors" not in src
    src = (ROOT / "mcp-servers/fangbridge_code_agent.py").read_text()
    for env_name in ("GEMINI_API_KEY", "DEEPSEEK_API_KEY",
                     "OPENROUTER_API_KEY"):
        assert env_name not in src  # gateway child owns provider keys


def test_risk_map_batch_d_governance_and_ratchet():
    data = json.loads((ROOT / "config/mcp-risk-map.json").read_text())
    for name in ("fangbridge_sentinel.py", "fangbridge_code_agent.py"):
        entry = data["modules"][name]
        assert entry["risk"] == "system"  # gate not downgraded by fix
        assert entry["signals"]["shell_true"] is False
        assert entry["signals"]["sudo"] is False
    assert data["counts"]["risk"]["system"] == 27
    assert data["counts"]["shell_true_modules"] == 24  # S3 removed two shell=True modules
    assert data["counts"]["sudo_modules"] == 6  # was 7
    assert data["ruff_baseline"]["E722"] == 141  # was 180
    assert data["ruff_baseline"]["S602"] == 57  # was 93
    quality = data["quality_baseline_system"]
    assert quality["modules"] == 27
    assert quality["ruff_E722"] == 2 and quality["ruff_S602"] == 1
    assert quality["mypy_errors"] == 166
    assert quality["mypy_files_with_errors"] == 15
    catalog = json.loads((ROOT / "config/tool-catalog.json").read_text())
    components = json.loads(
        (ROOT / "config/component-state.json").read_text())
    assert len(catalog["entries"]) == 129
    assert len(components["components"]) == 110
    assert os.environ.get("FANGBRIDGE_LIVE") != "1"  # hermetic marker
