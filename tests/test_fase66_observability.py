import sqlite3
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.observability import build_report, render_markdown


class ObservabilityTest(unittest.TestCase):
    def test_report_alerts_and_privacy(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "free-pool.toml"
            config.write_text('[providers.groq.quota]\nrpd = 2\n')
            ledger = root / "free.sqlite3"
            db = sqlite3.connect(ledger)
            db.execute("CREATE TABLE calls (ts REAL, provider TEXT, model TEXT,"
                       " alias TEXT, data_class TEXT, tokens_in INTEGER,"
                       " tokens_out INTEGER, neurons REAL, status INTEGER,"
                       " latency_ms INTEGER, outcome TEXT, error_kind TEXT)")
            db.execute("CREATE TABLE breakers (provider TEXT, open_until TEXT)")
            now = time.time()
            for outcome, status in (("success", 200), ("unknown", 429)):
                db.execute("INSERT INTO calls VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                           (now, "groq", "m", "maintenance", "public", 10, 5,
                            None, status, 100, outcome,
                            None if status == 200 else "rate_limited"))
            db.commit(); db.close()
            report = build_report(config, paths={
                "free_pool": ledger,
                "embed_shadow": root / "missing1",
                "proxy_shadow": root / "missing2"}, now=now)
            self.assertEqual(report["free_pool"]["summary"]["calls"], 2)
            self.assertEqual(report["free_pool"]["summary"]["outcome_coverage"], 0.5)
            self.assertTrue(any(a["kind"] == "quota_rpd" for a in report["alerts"]))
            text = render_markdown(report)
            self.assertIn("metadata only", text)
            self.assertNotIn("prompt", text.lower().replace(
                "no prompts", ""))


if __name__ == "__main__":
    unittest.main()
