"""Fase253 Batch B: diag/os hardening, injection negatives, ratchet."""
import json
import os
import stat
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-servers"))

import fangbridge_diag as diag  # noqa: E402
import fangbridge_mcp_diag as mcp_diag  # noqa: E402
import fangbridge_os as osmod  # noqa: E402

INJECTIONS = [
    "fangbridge-gateway; rm -rf /",
    "fangbridge-gateway$(id)",
    "fangbridge-gateway`id`",
    "--user",
    "-u",
    "fangbridge-gateway\nid",
    "fangbridge-gateway|id",
    "../fangbridge-gateway",
    "fangbridge-gateway/../../etc",
    "",
    "a b",
    None,
    42,
]


def _capture(module, monkeypatch, stdout="active\n", returncode=0):
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(
            returncode=returncode, stdout=stdout, stderr="")

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    return calls


def test_os_service_injection_rejected_without_subprocess(monkeypatch):
    calls = _capture(osmod, monkeypatch)
    for bad in INJECTIONS:
        assert "error" in osmod.service_manage("status", bad), bad
        assert "error" in osmod.service_manage("restart", bad), bad
        if bad is not None:  # None = all units, by design
            assert "error" in osmod.journalctl_logs(bad, 10), bad
    assert "error" in osmod.service_manage("stop", "fangbridge-gateway")
    assert "error" in osmod.service_manage("restart;id", "fangbridge-gateway")
    assert calls == []


def test_os_restart_only_fangbridge_units(monkeypatch):
    calls = _capture(osmod, monkeypatch)
    for denied in ("ssh", "ssh.service", "NetworkManager.service",
                   "openfang-daemon", "fangbridge", "fangbridge.service",
                   "fangbridge-gateway.timer", "FangBridge-gateway"):
        assert "error" in osmod.service_manage("restart", denied), denied
    assert calls == []
    out = osmod.service_manage("restart", "fangbridge-gateway")
    assert out["ok"] is True
    argv, kwargs = calls[0]
    assert argv == ["systemctl", "--user", "restart", "fangbridge-gateway"]
    assert "shell" not in kwargs
    out = osmod.service_manage("restart", "fangbridge-gateway.service")
    assert out["ok"] is True
    # status stays read-only for any valid unit name
    assert osmod.service_manage("status", "ssh.service")["status"] == "active"


def test_os_limit_clamped_never_reaches_argv_raw(monkeypatch):
    calls = _capture(osmod, monkeypatch, stdout="line\n")
    osmod.journalctl_logs("fangbridge-gateway", "5; rm -rf /")
    assert calls[-1][0][-3:] == ["-n", "50", "--no-pager"]
    osmod.journalctl_logs("fangbridge-gateway", 10 ** 9)
    assert calls[-1][0][-3:] == ["-n", "200", "--no-pager"]
    osmod.journalctl_logs(None, -5)
    assert calls[-1][0] == ["journalctl", "-n", "1", "--no-pager"]
    osmod.journalctl_logs(None, True)
    assert calls[-1][0][-3:] == ["-n", "50", "--no-pager"]
    for argv, kwargs in calls:
        assert isinstance(argv, list) and "shell" not in kwargs
    assert osmod._clamp_limit("7", 20, 100) == 7
    assert len(osmod.system_events("1;id")) <= 20


def test_os_notify_validation_and_argv(monkeypatch):
    calls = _capture(osmod, monkeypatch, stdout="")
    assert osmod.notify("t", "b", icon="--help") is False
    assert osmod.notify("t", "b", icon="x;id") is False
    assert osmod.notify("t", "b", urgency="critical;id") is False
    assert osmod.notify(None, "b") is False
    assert calls == []
    assert osmod.notify("-h", "body") is True
    argv, kwargs = calls[0]
    assert argv[:5] == ["notify-send", "-i", "dialog-information",
                        "-u", "normal"]
    assert argv[5:] == ["--", "-h", "body"]  # title cannot become an option
    assert "shell" not in kwargs


def test_os_no_shell_no_escalation_in_source():
    for name in ("fangbridge_os.py", "fangbridge_diag.py",
                 "fangbridge_mcp_diag.py"):
        src = (ROOT / "mcp-servers" / name).read_text()
        assert "shell=True" not in src, name
        assert "os.system" not in src and "os.popen" not in src, name
        assert "sudo" not in src, name


def test_os_ufw_apparmor_unprivileged(monkeypatch):
    calls = _capture(osmod, monkeypatch, stdout="", returncode=1)
    out = osmod.ufw_status()
    assert "nessuna escalation" in out["ufw"]
    assert calls[0][0] == ["ufw", "status", "verbose"]
    out = osmod.apparmor_status()
    assert "nessuna escalation" in out["note"]
    assert calls[1][0] == ["aa-status"]


def test_diag_fixed_argv_only(monkeypatch):
    calls = _capture(diag, monkeypatch, stdout="active\n")
    result = diag.service_diag()
    assert result == {"openfang": "active", "ssh": "active",
                      "cron": "active"}
    assert [argv for argv, _ in calls] == [
        ["systemctl", "--user", "is-active", "openfang-daemon.service"],
        ["systemctl", "is-active", "ssh.service"],
        ["systemctl", "is-active", "cron.service"],
    ]
    assert all("shell" not in kwargs for _, kwargs in calls)
    # tools take no arguments: injected arguments are ignored entirely
    calls.clear()
    resp = diag.handle({"method": "tools/call", "id": 1, "params": {
        "name": "fangbridge_diag_network",
        "arguments": {"host": "x; rm -rf /", "service": "--user"}}})
    assert "result" in resp
    for argv, _ in calls:
        assert all("rm" not in part and ";" not in part for part in argv)


def test_mcp_diag_metadata_only_and_modes(tmp_path, monkeypatch):
    log_dir = tmp_path / "diag"
    monkeypatch.setattr(mcp_diag, "LOG_DIR", str(log_dir))
    mcp_diag.diag_log(
        "srv\x00;id", {"method": "tools/call",
                       "params": {"name": "tool\nname"},
                       "secret_body": "must-not-be-logged"},
        {"result": {"content": "must-not-be-logged"}},
        latency_ms=-5, error="e" * 500)
    files = list(log_dir.glob("mcp_*.jsonl"))
    assert len(files) == 1
    assert stat.S_IMODE(log_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE(files[0].stat().st_mode) == 0o600
    text = files[0].read_text()
    assert "must-not-be-logged" not in text
    entry = json.loads(text)
    assert entry["server"] == "srv;id" and entry["tool"] == "toolname"
    assert entry["latency_ms"] == 0 and len(entry["error"]) == 200
    with files[0].open("a") as handle:
        handle.write("not json\n{\"server\": 7, \"ok\": false}\n")
    summary = mcp_diag.diag_summary()
    assert summary["calls"] == 2 and summary["fail"] == 1
    assert summary["status"] == "degraded"


def test_risk_map_batch_b_counts():
    data = json.loads((ROOT / "config/mcp-risk-map.json").read_text())
    for name in ("fangbridge_os.py", "fangbridge_diag.py"):
        entry = data["modules"][name]
        assert entry["risk"] == "system", name
        assert entry["catalog_status"] == "active", name
        assert entry["signals"]["shell_true"] is False, name
        assert entry["signals"]["sudo"] is False, name
    assert data["counts"]["shell_true_modules"] == 24  # S3 removed two shell=True modules
    assert data["counts"]["sudo_modules"] == 6  # Fase260, was 7
    assert data["counts"]["risk"]["system"] == 27
    assert data["ruff_baseline"]["E722"] == 141  # Fase260, was 180
    assert data["ruff_baseline"]["S602"] == 57  # Fase260, was 93
    assert data["quality_baseline_system"]["ruff_S602"] == 1  # Fase260
    assert data["quality_baseline_system"]["ruff_E722"] == 2  # Fase260
    assert data["quality_baseline_system"]["mypy_errors"] == 166  # Fase254
    assert os.environ.get("FB_BATCH_B") is None  # no live/default switch
