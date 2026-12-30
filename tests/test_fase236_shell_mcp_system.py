"""Fase236: shell MCP system credentials/autonomous/shell hardening."""
import importlib.util
import io
import os
import stat
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MCP = ROOT / "mcp-servers"


def load(name):
    sys.path.insert(0, str(MCP))
    spec = importlib.util.spec_from_file_location(name, MCP / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_no_shell_true_or_bare_except_in_hardened_modules():
    for name in ("fangbridge_shell", "fangbridge_autonomous_executor", "fangbridge_credentials"):
        text = (MCP / f"{name}.py").read_text()
        assert "shell=True" not in text
        assert "\n            except:" not in text
        assert "os.system" not in text


def test_s3_shell_safety_regressions():
    spec = importlib.util.spec_from_file_location(
        "test_shell_safety_s3", ROOT / "tests" / "test_shell_safety_s3.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(module.TestShellSafetyS3)
    result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
    assert result.wasSuccessful(), result.failures + result.errors


def test_credentials_roundtrip_fb1_and_600(tmp_path, monkeypatch):
    cred = load("fangbridge_credentials")
    if not cred.HAS_AES:
        return
    monkeypatch.setattr(cred, "CREDS_FILE", str(tmp_path / "credentials.enc"))
    monkeypatch.setattr(cred, "MASTER_HASH_FILE", str(tmp_path / ".master_hash"))
    monkeypatch.setattr(cred, "_MASTER_PASSWORD", None)
    assert cred.init_master("correct horse")["ok"] is True
    assert cred.set_credential("svc", "k", "v-secret")["stored"] is True
    assert cred.get_credential("svc")["value"] == "v-secret"
    for f in (tmp_path / "credentials.enc", tmp_path / ".master_hash"):
        assert stat.S_IMODE(os.stat(f).st_mode) == 0o600
    assert (tmp_path / "credentials.enc").read_text().startswith("fb1:600000:")
    monkeypatch.setattr(cred, "_MASTER_PASSWORD", None)
    assert cred.init_master("wrong")["ok"] is False


def test_credentials_legacy_decrypt_still_readable():
    cred = load("fangbridge_credentials")
    if not cred.HAS_AES:
        return
    import base64
    key, salt = cred._derive_key("pw", iterations=cred.LEGACY_PBKDF2_ITERATIONS)
    nonce = os.urandom(12)
    ct = cred.AESGCM(key).encrypt(nonce, b"legacy", None)
    legacy = base64.b64encode(salt + nonce + ct).decode()
    assert cred._decrypt(legacy, "pw") == "legacy"


def test_autonomous_unknown_tentacle_skipped(tmp_path, monkeypatch):
    auto = load("fangbridge_autonomous_executor")
    plan = tmp_path / "plan.json"
    plan.write_text('{"complexity":"x","tentacles":[{"name":"nope"},{"name":"epistemic_check"}],"message":"hi"}')
    monkeypatch.setattr(auto, "PLAN_FILE", str(plan))
    monkeypatch.setattr(auto, "RESULTS_FILE", str(tmp_path / "results.json"))
    out = auto.execute_plan()
    assert out["executed"] == 2
    assert stat.S_IMODE(os.stat(tmp_path / "results.json").st_mode) == 0o600
