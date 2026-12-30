"""Fase252 Batch A: dbus/chrome hardening + governance fail-closed."""
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-servers"))

import claw_dbus  # noqa: E402
import fangbridge_chrome_manager as chrome  # noqa: E402
import fangbridge_dbus_bridge as bridge  # noqa: E402

INJECTIONS = [
    "org.example.X; rm -rf /",
    "org.example.X$(id)",
    "org.example.X`id`",
    "--system",
    "org.example.X\nid",
    "org.example.X|id",
    "",
]


def _capture(module, monkeypatch):
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=0, stdout="ok\n", stderr="")

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    return calls


def test_claw_dbus_injection_rejected_without_subprocess(monkeypatch):
    calls = _capture(claw_dbus, monkeypatch)
    for bad in INJECTIONS:
        if bad:  # empty interface = listen to all, valid
            assert "error" in claw_dbus.dbus_listen(bad, 1)
        assert "error" in claw_dbus.dbus_send(
            bad, "/org/example", "org.example.I", "Ping")
        assert "error" in claw_dbus.dbus_send(
            "org.example.S", bad, "org.example.I", "Ping")
        assert "error" in claw_dbus.dbus_send(
            "org.example.S", "/org/example", bad, "Ping")
        assert "error" in claw_dbus.dbus_send(
            "org.example.S", "/org/example", "org.example.I", bad)
    # free-form string args are the old shell surface: rejected
    assert "error" in claw_dbus.dbus_send(
        "org.example.S", "/org/example", "org.example.I", "Ping",
        "string:x; id")
    assert "error" in claw_dbus.dbus_send(
        "org.example.S", "/org/example", "org.example.I", "Ping",
        ["--system"])
    assert calls == []


def test_claw_dbus_argv_only_session(monkeypatch):
    calls = _capture(claw_dbus, monkeypatch)
    out = claw_dbus.dbus_send(
        "org.example.S", "/org/example", "org.example.I", "Ping",
        ["string:hello"])
    assert out["sent"] is True
    argv, kwargs = calls[0]
    assert argv[:2] == ["dbus-send", "--session"]
    assert "shell" not in kwargs
    claw_dbus.dbus_listen("org.example.I", 999)
    argv, kwargs = calls[1]
    assert argv[:4] == ["timeout", "30", "dbus-monitor", "--session"]
    assert "shell" not in kwargs


def test_bridge_injection_and_bus_default_session(monkeypatch):
    calls = _capture(bridge, monkeypatch)
    for bad in INJECTIONS:
        assert bridge.dbus_call(
            bad, "/org/example", "org.example.I", "Ping")["ok"] is False
        assert bridge.dbus_emit(bad, "Ping")["ok"] is False
        assert bridge.dbus_property(
            "org.example.S", "/org/example", "org.example.I",
            bad)["ok"] is False
    assert bridge.dbus_call(
        "org.example.S", "/org/example", "org.example.I", "Ping",
        args="s hello")["ok"] is False
    assert bridge.dbus_call(
        "org.example.S", "/org/example", "org.example.I", "Ping",
        bus="root")["ok"] is False
    assert bridge.dbus_property(
        "org.example.S", "/org/example", "org.example.I", "Prop",
        action="set", value="x")["ok"] is False  # signature required
    assert calls == []

    out = bridge.dbus_call(
        "org.example.S", "/org/example", "org.example.I", "Ping")
    assert out["ok"] is True and out["bus"] == "session"
    argv, kwargs = calls[0]
    assert argv[:3] == ["busctl", "--user", "call"]
    assert "shell" not in kwargs
    assert "command" not in out
    bridge.dbus_emit("org.example.I", "Ping", "body")
    argv, _ = calls[1]
    assert argv[:3] == ["gdbus", "emit", "--session"]


def test_chrome_no_shell_no_memory_scrape(monkeypatch):
    src = (ROOT / "mcp-servers/fangbridge_chrome_manager.py").read_text()
    assert "shell=True" not in src
    assert "pkill" not in src.replace("no pkill by name pattern", "")
    assert ")/mem" not in src and "strings " not in src

    monkeypatch.setattr(chrome, "_chrome_processes", lambda: [
        {"pid": 4242, "rss_kb": 204800, "state": "S"},
        {"pid": 4243, "rss_kb": 102400, "state": "T"},
    ])
    killed = []
    monkeypatch.setattr(chrome.os, "kill",
                        lambda pid, sig: killed.append((pid, sig)))
    status = chrome.chrome_status()
    assert status == {"running": True, "pids": 2, "rss_mb": 300,
                      "state": "stopped"}
    out = chrome.chrome_kill(save_tabs=True)
    assert out["tabs_saved"] is False and out["signalled"] == 2
    assert [pid for pid, _ in killed] == [4242, 4243]


def _risk_module():
    loader = importlib.machinery.SourceFileLoader(
        "fang_mcp_risk_map", str(ROOT / "scripts/fang-mcp-risk-map"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def test_governance_catalog_status_and_baselines():
    data = json.loads((ROOT / "config/mcp-risk-map.json").read_text())
    for name in ("claw_dbus.py", "fangbridge_dbus_bridge.py",
                 "fangbridge_chrome_manager.py"):
        entry = data["modules"][name]
        assert entry["catalog_status"] == "active", name
        assert entry["signals"]["shell_true"] is False, name
    nulls = sum(1 for e in data["modules"].values()
                if e["catalog_status"] is None)
    assert nulls <= 85  # was 188 before underscore/hyphen fix
    assert data["counts"]["shell_true_modules"] == 24  # S3 removed two shell=True modules
    assert data["ruff_baseline"]["S602"] == 57  # Fase260 Batch D
    assert data["quality_baseline_system"]["ruff_S602"] == 1  # Fase260 Batch D
    assert data["quality_baseline_system"]["mypy_errors"] == 166  # Fase254


def test_governance_mypy_broken_fails_closed(monkeypatch):
    mod = _risk_module()

    def fake_run(argv, **kwargs):
        if "mypy" in str(argv[0]):
            return SimpleNamespace(returncode=2, stdout="",
                                   stderr="mypy: fatal error")
        return SimpleNamespace(returncode=0, stdout="[]", stderr="")

    monkeypatch.setattr(mod, "subprocess",
                        SimpleNamespace(run=fake_run,
                                        TimeoutExpired=TimeoutError))
    assert mod.quality_counts(ROOT) is None
