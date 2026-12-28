"""Fase148 — hermetic coverage subset: niente dipendenze locali.

CI coverage subset rossa 18 failed: path ~/.deepseek hardcoded nei
test router/memory/defense, src/fangbridge/agents nascosto da
.gitignore `agents/` non ancorato, INSERT posizionale memories
rotto dalle colonne additive R4, sandbox che controllava esistenza
prima di sensibilita', catalogo/profili locali in Fase43/48, test
Fase35 che confondeva override strict e ratchet, sid sessione a
risoluzione secondo (collisioni). Qui le regressioni mirate.
"""
import asyncio
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class Fase148HermeticCoverage(unittest.TestCase):
    def test_agents_source_tracked_and_importable(self):
        # .gitignore ancorato a root, sorgente agents nel repo/wheel src.
        ignore = (ROOT / ".gitignore").read_text()
        self.assertIn("\n/agents/\n", ignore)
        self.assertNotIn("\nagents/\n", ignore)
        for name in ("__init__.py", "autonomy.py", "code_intel.py",
                     "system_ops.py"):
            self.assertTrue(
                (ROOT / "src/fangbridge/agents" / name).is_file(), name)
        from fangbridge.agents.autonomy import Autonomy
        aut = Autonomy()
        for action in aut.ALLOWED_ACTIONS:
            result = asyncio.run(aut.policy_check(action))
            self.assertTrue(result["allowed"], action)

    def test_memory_upsert_explicit_columns(self):
        # Colonne additive R4 (19) non devono rompere lo store (14).
        text = (ROOT / "mcp-servers/fangbridge_memory.py").read_text()
        self.assertIn("INSERT INTO memories (id, content, embedding", text)
        self.assertNotIn("INSERT INTO memories VALUES", text)

    def test_sandbox_sensitive_refused_even_if_missing(self):
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home}
            for spec in (f"{home}/.ssh", f"{home}/.deepseek",
                         f"{home}/.config/fangbridge"):
                proc = subprocess.run(
                    [sys.executable, str(ROOT / "scripts/fang-sandbox"),
                     "--ro", f"{spec}:/mnt/x", "--", "/bin/true"],
                    capture_output=True, text=True, timeout=30, env=env)
                self.assertNotEqual(proc.returncode, 0, spec)
                self.assertIn("rifiutato", proc.stderr, spec)

    def test_session_ids_unique_and_parent_created(self):
        from fangbridge.core.session import SessionStore
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "nested" / "sessions.db"
            store = SessionStore(str(db))
            ids = [asyncio.run(store.save(f"s{i}", {"i": i}))
                   for i in range(5)]
            self.assertEqual(len(set(ids)), 5)
            self.assertTrue(all(s.startswith("ses_") for s in ids))
            self.assertGreaterEqual(
                len(asyncio.run(store.list_sessions(limit=10))), 5)

    def test_coverage_tests_no_home_deepseek_subprocess_base(self):
        for name in ("test_defense_policy.py", "test_import_router.py",
                     "test_router.py", "test_memory.py"):
            text = (ROOT / "tests" / name).read_text()
            self.assertNotIn('expanduser("~/.deepseek', text, name)
            self.assertNotIn("expanduser('~/.deepseek", text, name)


if __name__ == "__main__":
    unittest.main()
