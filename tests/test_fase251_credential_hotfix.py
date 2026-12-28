"""Fase251 credential hotfix: generic patterns, fail-closed modules.

Synthetic samples are built by concatenation so this file itself does
not contain a literal credential pattern.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _scanner():
    loader = importlib.machinery.SourceFileLoader(
        "fang_leak_scan", str(ROOT / "scripts" / "fang-leak-scan"))
    spec = importlib.util.spec_from_loader("fang_leak_scan", loader)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_scanner_catches_generic_sudo_password_pipe():
    sample = "echo " + "hunter" + "2 | sudo " + "-S systemctl restart x"
    assert "sudo_echo_pipe" in _scanner().scan_text("mcp-servers/x.py", sample)
    quoted = "echo '" + "hunter" + "2' | sudo " + "-S -k apt-get purge x"
    assert "sudo_echo_pipe" in _scanner().scan_text("a.sh", quoted)


def test_scanner_ignores_templates_and_env_refs():
    scan = _scanner().scan_text
    assert scan("docs/x.md", "echo '{password}' | sudo " + "-S {cmd}") == []
    assert scan("a.sh", 'echo "$PW" | sudo ' + "-S true") == []


def test_scanner_catches_header_and_env_default_literals():
    scan = _scanner().scan_text
    header = '{"X-API-Key": "' + "weak" + 'key"}'
    assert "header_api_key_literal" in scan("mcp-servers/x.py", header)
    env = 'S = os.environ.get("FB_SECRET", "' + "weak" + 'default")'
    assert "env_default_credential" in scan("mcp-servers/x.py", env)
    # Fixtures under tests/ are allowed for these two categories.
    assert scan("tests/test_x.py", header) == []


def test_hotfixed_modules_have_no_embedded_credentials():
    scan = _scanner().scan_text
    for rel in [
        "mcp-servers/fangbridge_error_boundary.py",
        "mcp-servers/fangbridge_sentinel.py",
        "mcp-servers/fangbridge_android.py",
        "mcp-servers/fangbridge_auth.py",
        "automations/phaseA-exec.sh",
    ]:
        path = ROOT / rel
        if not path.exists():
            continue  # automations/ is private-only, excluded from public sync
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "sudo -S" not in text, rel
        assert scan(rel, text) == [], rel


def test_auth_fail_closed_without_secret(tmp_path):
    env = {**os.environ, "HOME": str(tmp_path)}
    env.pop("FB_SECRET", None)
    code = (
        "import fangbridge_auth as a\n"
        "try:\n"
        "    a.create_jwt('t1')\n"
        "    print('JWT_CREATED')\n"
        "except RuntimeError:\n"
        "    print('JWT_FAIL_CLOSED')\n"
        "print('VERIFY', a.verify_jwt('x.y.z'))\n"
        "print('ROLE', a.create_key('t1')['role'])\n"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT / "mcp-servers",
        env=env, capture_output=True, text=True, timeout=30)
    assert "JWT_FAIL_CLOSED" in out.stdout, out.stdout + out.stderr
    assert "VERIFY None" in out.stdout
    assert "ROLE viewer" in out.stdout


def test_syncthing_key_from_env_only(monkeypatch):
    sys.path.insert(0, str(ROOT / "mcp-servers"))
    try:
        import fangbridge_android as android
    finally:
        sys.path.pop(0)
    monkeypatch.setenv("SYNCTHING_API_KEY", "from-env")
    assert android._syncthing_api_key() == "from-env"
