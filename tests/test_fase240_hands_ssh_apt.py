"""Fase240: hands/ssh/apt hardening — injection negative tests (mock)."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MCP = ROOT / "mcp-servers"
HARDENED = ("fangbridge_apt", "fangbridge_hands",
            "fangbridge_hands_unified", "claw_ssh",
            "fangbridge_ssh_remote")


def load(name):
    sys.path.insert(0, str(MCP))
    spec = importlib.util.spec_from_file_location(name, MCP / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_no_shell_true_or_bare_except_in_hardened_modules():
    for name in HARDENED:
        text = (MCP / f"{name}.py").read_text()
        assert "shell=True" not in text, name
        assert "\n        except:" not in text, name
        assert "\n    except:" not in text, name
        assert "except: " not in text, name
        assert "StrictHostKeyChecking=no" not in text, name


def test_apt_package_injection_rejected():
    apt = load("fangbridge_apt")
    for bad in ("pkg; rm -rf /", "pkg && id", "$(id)", "-y", "--force",
                "Pkg", "a", "pkg|cat", "pkg'quote", ""):
        with pytest.raises(ValueError):
            apt.validate_packages(bad)
    assert apt.validate_packages("python3 git:amd64 libstdc++6") == [
        "python3", "git:amd64", "libstdc++6"]
    # handle() path: error, no subprocess reached (mock would explode)
    out = apt.handle({"method": "tools/call", "id": 1, "params": {
        "name": "apt_install",
        "arguments": {"packages": "x; id"}}})
    assert "non valido" in out["result"]["content"][0]["text"]


def test_apt_allowlist_rejects_other_commands():
    apt = load("fangbridge_apt")
    for argv in (["rm", "-rf", "/"], ["apt-get", "install", "-y", "x;id"],
                 ["apt-get", "update", "-qq", "extra"],
                 ["snap", "remove", "x"], ["sh", "-c", "id"]):
        assert "error" in apt._run(argv)


def test_apt_password_only_via_stdin_never_argv(monkeypatch):
    apt = load("fangbridge_apt")
    monkeypatch.setattr(apt, "PASS", "fake-test-pass")
    monkeypatch.setattr(apt, "_sudo_cached", lambda: False)
    calls = []

    def fake_run(argv, **kw):
        calls.append((argv, kw))
        return subprocess.CompletedProcess(argv, 0, stdout="ok", stderr="")

    monkeypatch.setattr(apt.subprocess, "run", fake_run)
    out = apt._run(["apt-get", "install", "-y", "git"], 60)
    assert out["ok"] is True and out["mode"] == "password"
    argv, kw = calls[0]
    assert argv[:4] == ["sudo", "-S", "-p", ""]
    assert all("fake-test-pass" not in str(a) for a in argv)
    assert kw["input"] == "fake-test-pass\n"
    assert kw.get("shell") is not True


def test_apt_sudo_unlock_wrong_password_not_persisted(monkeypatch, tmp_path):
    apt = load("fangbridge_apt")
    target = tmp_path / "sudo_pass"
    monkeypatch.setattr(apt, "PASS_FILE", str(target))
    seen = {}

    def fake_run(argv, **kw):
        seen["argv"], seen["kw"] = argv, kw
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr="no")

    monkeypatch.setattr(apt.subprocess, "run", fake_run)
    out = apt.sudo_unlock("wrong-pass")
    assert out["unlocked"] is False
    assert not target.exists()
    assert all("wrong-pass" not in str(a) for a in seen["argv"])
    assert seen["kw"]["input"] == "wrong-pass\n"


def test_apt_list_filter_injection_rejected():
    apt = load("fangbridge_apt")
    assert "error" in apt._apt_list("x; id")
    assert "error" in apt._apt_list("-rf")
    assert "error" in apt._apt_search("-oProxyCommand=id")


def test_hands_unified_service_injection_rejected(monkeypatch):
    uni = load("fangbridge_hands_unified")
    called = []
    monkeypatch.setattr(
        uni.subprocess, "run",
        lambda *a, **k: called.append(a) or subprocess.CompletedProcess(
            a[0], 0, stdout="", stderr=""))
    for bad in ("x; rm -rf /", "$(id)", "-oProxy", "a b", ""):
        assert uni._service_active(bad) is False
    assert called == []
    assert uni._service_active("engram-http") is True
    assert called[0][0] == ["systemctl", "--user", "is-active", "--",
                            "engram-http.service"]
    assert isinstance(uni._ram(), int)
    assert 0 <= uni._disk() <= 100


def test_hands_ram_from_meminfo():
    hands = load("fangbridge_hands")
    out = hands.router_route("quanta ram")
    assert out["routed"] is True and out["text"].startswith("RAM: ")
    assert isinstance(hands._check_ram(), bool)


def test_claw_ssh_host_option_injection_rejected(monkeypatch):
    claw = load("claw_ssh")
    monkeypatch.setattr(
        claw.subprocess, "run",
        lambda *a, **k: pytest.fail("subprocess non deve partire"))
    for bad in ("-oProxyCommand=id", "-Fconfig", "host;id", "a b", ""):
        assert "error" in claw.ssh_exec(bad, "id")
    assert "error" in claw.scp_upload("host", "-oProxyCommand=id", "/tmp/x")
    assert "error" in claw.scp_download("host", "/tmp/x", "-rf")


def test_ssh_remote_quotes_path_and_pattern(monkeypatch):
    # fangbridge_rate_limiter lives in mcp-servers; load() adds it to path.
    remote = load("fangbridge_ssh_remote")
    commands = []
    monkeypatch.setattr(
        remote, "ssh",
        lambda cmd, timeout=30: commands.append(cmd) or ("OK REMOVED", "", 0))
    remote.handle({"method": "tools/call", "id": 1, "params": {
        "name": "ssh_read", "arguments": {"path": "/tmp/x; rm -rf /"}}})
    assert commands[-1] == "cat -- '/tmp/x; rm -rf /'"
    remote.handle({"method": "tools/call", "id": 1, "params": {
        "name": "ssh_rm", "arguments": {"path": "$(id)"}}})
    assert commands[-1].startswith("rm -f -- '$(id)'")
    remote.handle({"method": "tools/call", "id": 1, "params": {
        "name": "ssh_grep",
        "arguments": {"pattern": "a'b", "path": "/tmp/f;id"}}})
    assert "'a'\"'\"'b'" in commands[-1]
    assert "'/tmp/f;id'" in commands[-1]


def test_ssh_remote_env_validation(monkeypatch):
    remote = load("fangbridge_ssh_remote")
    monkeypatch.setattr(remote, "SSH_HOST", "-oProxyCommand=id")
    out, err, rc = remote.ssh("id")
    assert rc == -1 and "non validi" in err
    monkeypatch.setattr(remote, "SSH_HOST", "localhost")
    monkeypatch.setattr(remote, "SSH_PORT", "99999")
    assert remote.ssh("id")[2] == -1
