import json
import os
import re
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.security_cli import (GuardError, clean_env, run_guarded,
                                     safedep_command, semgrep_command)


def fake_bin(directory: Path, body: str) -> Path:
    path = directory / "fake-tool"
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


class TestFase78Guards(unittest.TestCase):
    def test_semgrep_command_locale_sicuro(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "mod.py"
            target.write_text("x = 1\n")
            cmd, env = semgrep_command([target], Path(tmp) / "o.sarif",
                                       "internal")
            joined = " ".join(cmd)
            self.assertIn("--metrics=off", joined)
            self.assertIn("--disable-version-check", joined)
            self.assertIn("--jobs 1", joined)
            self.assertIn("--sarif", joined)
            self.assertIn("config/semgrep-rules.yml", joined)
            self.assertNotIn("auto", cmd)
            self.assertEqual(env["SEMGREP_SEND_METRICS"], "off")
            with self.assertRaises(GuardError):
                semgrep_command([target], None, "secret")
            secret = Path(tmp) / ".env"
            secret.write_text("x")
            with self.assertRaises(GuardError):
                semgrep_command([secret], None, "internal")

    def test_safedep_solo_public_fuori_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "package.json"
            target.write_text("{}")
            cmd, _ = safedep_command(target, Path(tmp) / "o.sarif",
                                     "public")
            self.assertIn("--malware-query", cmd)
            self.assertNotIn("cloud", cmd)
            for cls in ("internal", "secret"):
                with self.assertRaises(GuardError):
                    safedep_command(target, None, cls)
            with self.assertRaises(GuardError):
                safedep_command(ROOT / "pyproject.toml", None, "public")

    def test_env_senza_segreti(self):
        os.environ["FANG_TEST_API_KEY"] = "synthetic"
        try:
            env = clean_env()
        finally:
            del os.environ["FANG_TEST_API_KEY"]
        self.assertNotIn("FANG_TEST_API_KEY", env)
        self.assertEqual(env["DO_NOT_TRACK"], "1")

    def test_run_blocked_timeout_e_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = run_guarded([str(Path(tmp) / "assente")], {}, 5)
            self.assertEqual(missing["status"], "blocked_not_installed")
            self.assertEqual(missing["exit_code"], 3)
            slow = fake_bin(Path(tmp), "sleep 5\n")
            timed = run_guarded([str(slow)], {}, 1)
            self.assertEqual(timed["status"], "timeout")
            self.assertEqual(timed["exit_code"], 124)
            fast = fake_bin(Path(tmp), "echo sarif-sintetico\n")
            ok = run_guarded([str(fast)], {}, 5)
            self.assertEqual(ok["status"], "ok")
            self.assertIn("sarif-sintetico", ok["stdout"])

    def test_regole_locali_e_fixture(self):
        rules = (ROOT / "config/semgrep-rules.yml").read_text()
        for rule in ("fangbridge-shell-true", "fangbridge-pickle-load",
                     "fangbridge-eval-exec",
                     "fangbridge-yaml-unsafe-load",
                     "fangbridge-requests-verify-false",
                     "fangbridge-sql-string-format",
                     "fangbridge-weak-hash",
                     "fangbridge-subprocess-no-timeout"):
            self.assertIn(rule, rules)
        fixture = (ROOT / "tests/fixtures/semgrep/"
                   "semgrep-rules.py").read_text()
        self.assertGreaterEqual(fixture.count("# ruleid:"), 8)
        self.assertGreaterEqual(fixture.count("# ok:"), 5)

    def test_pin_e_registry_opt_in(self):
        pins = json.loads((ROOT / "config/p1-pins.json").read_text())
        for tool in ("semgrep", "safedep-vet"):
            self.assertEqual(pins[tool]["status"], "opt_in")
            self.assertRegex(pins[tool]["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(pins[tool]["version"])
            self.assertTrue(pins[tool]["license"])
        registry = json.loads(
            (ROOT / "config/p1-gate-registry.json").read_text())
        by_id = {c["id"]: c for c in registry["candidates"]}
        self.assertEqual(by_id["semgrep"]["status"], "opt_in")
        self.assertEqual(by_id["safedep-vet"]["status"], "opt_in")
        for tool, version in (("jscpd", "5.4.4"),
                              ("markitdown", "0.1.10")):
            self.assertEqual(by_id[tool]["status"], "opt_in")
            self.assertEqual(by_id[tool]["pin_version"], version)
            self.assertEqual(by_id[tool]["pin_version"], pins[tool]["version"])
            self.assertEqual(by_id[tool]["license"], pins[tool]["license"])
            self.assertEqual(pins[tool]["status"], "opt_in")
        self.assertRegex(pins["jscpd"]["integrity_sha512"],
                         r"^sha512-[A-Za-z0-9+/]{86}={0,2}$")
        self.assertRegex(pins["markitdown"]["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(by_id["kokoro"]["status"], "blocked")
        self.assertEqual(by_id["freelm"]["status"], "blocked")
        others = [c for c in registry["candidates"]
                  if c["id"] not in ("semgrep", "safedep-vet", "dbhub", "diffci", "playwright", "serena", "arxiv", "exa", "firecrawl", "jscpd", "markitdown", "kokoro", "freelm")]
        self.assertTrue(all(c["status"].startswith("not_")
                            for c in others))
        state = json.loads(
            (ROOT / "config/component-state.json").read_text())
        comp = {c["id"]: c["state"] for c in state["components"]}
        self.assertEqual(comp["semgrep-local"], "opt_in")
        self.assertEqual(comp["safedep-vet"], "opt_in")
        self.assertEqual(comp["p1-candidates"], "blocked")


if __name__ == "__main__":
    unittest.main()
