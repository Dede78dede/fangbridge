import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.p1_gate import audit, hashes, load_registry


class TestFase73(unittest.TestCase):
    def test_registry_coerente(self):
        self.assertEqual(audit(ROOT), [])
        registry = load_registry(ROOT)
        self.assertEqual(len(registry["candidates"]), 13)
        by_id = {c["id"]: c for c in registry["candidates"]}
        self.assertEqual(by_id["semgrep"]["status"], "opt_in")
        self.assertEqual(by_id["safedep-vet"]["status"], "opt_in")
        self.assertEqual(by_id["jscpd"]["status"], "opt_in")
        self.assertEqual(by_id["markitdown"]["status"], "opt_in")
        self.assertEqual(by_id["kokoro"]["status"], "blocked")
        self.assertEqual(by_id["freelm"]["status"], "blocked")
        self.assertTrue(all(c["status"].startswith("not_")
                            for c in registry["candidates"]
                            if c["id"] not in ("semgrep", "safedep-vet", "dbhub", "diffci", "playwright", "serena", "arxiv", "exa", "firecrawl", "jscpd", "markitdown", "kokoro", "freelm")))

    def test_rileva_latest_segreto_e_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "repo"
            for rel in ("config", "evals", "docs"):
                shutil.copytree(ROOT / rel, dst / rel)
            (dst / "config/p1-examples/bad.example").write_text(
                "cmd = npx @playwright/mcp@latest\n"
                "api_key = abcdefghijklmnop1234\n")
            registry = json.loads(
                (dst / "config/p1-gate-registry.json").read_text())
            registry["candidates"][0]["status"] = "installed"
            (dst / "config/p1-gate-registry.json").write_text(
                json.dumps(registry))
            findings = audit(dst)
            self.assertTrue(any("@latest" in f for f in findings))
            self.assertTrue(any("segreto" in f for f in findings))
            self.assertTrue(any("status" in f for f in findings))

    def test_hashes_registrati(self):
        result = hashes(ROOT)
        self.assertIn("config/p1-gate-registry.json", result)
        self.assertTrue(all(len(v) == 64 for v in result.values()))


if __name__ == "__main__":
    unittest.main()
