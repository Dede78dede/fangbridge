import json
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.observability import (build_report, dedupe_alerts,
                                      normalize_outcome_record)
from fangbridge.transcript_recall import CANARY


class TestFase75(unittest.TestCase):
    def test_normalize_allowlist_canary(self):
        record = normalize_outcome_record({
            "component": "meta-router", "outcome": "strano",
            "prompt": f"segreto {CANARY}", "api_key": CANARY,
            "error_text": CANARY, "session_id": "sessione-123",
            "latency_ms": 42})
        blob = json.dumps(record)
        self.assertNotIn(CANARY, blob)
        self.assertNotIn("sessione-123", blob)
        self.assertEqual(record["outcome"], "unknown")
        self.assertEqual(record["unknown_reason"], "not_recorded")
        self.assertEqual(len(record["session_hash"]), 12)
        ok = normalize_outcome_record({"outcome": "ok",
                                       "unknown_reason": "process_dead"})
        self.assertNotIn("unknown_reason", ok)

    def test_dedupe_cooldown(self):
        alerts = [{"kind": "auth_errors", "provider": "groq",
                   "level": "warning", "message": "x"}]
        kept, state = dedupe_alerts(alerts, now=1000.0)
        self.assertEqual(len(kept), 1)
        kept2, _ = dedupe_alerts(alerts, state, now=2000.0)
        self.assertEqual(kept2, [])
        kept3, _ = dedupe_alerts(alerts, state, now=1000.0 + 90000)
        self.assertEqual(len(kept3), 1)

    def test_report_new_alerts_and_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "free-pool.toml"
            config.write_text("[providers.groq.quota]\nrpd = 1000\n")
            ledger = root / "free.sqlite3"
            db = sqlite3.connect(ledger)
            db.execute("CREATE TABLE calls (ts REAL, provider TEXT, "
                       "status INTEGER, latency_ms INTEGER, "
                       "tokens_in INTEGER, tokens_out INTEGER, "
                       "outcome TEXT, error_kind TEXT)")
            db.execute("CREATE TABLE breakers (provider TEXT, "
                       "open_until TEXT)")
            now = time.time()
            rows = [(now, "groq", 401, 10, 0, 0, "error", "auth")] * 3
            rows += [(now, "groq", 429, 10, 0, 0, "error",
                      "rate_limited")] * 5
            rows += [(now, "groq", 504, 10, 0, 0, "unknown",
                      "timeout")] * 4
            db.executemany("INSERT INTO calls VALUES (?,?,?,?,?,?,?,?)",
                           rows)
            db.commit()
            db.close()
            report = build_report(config, paths={
                "free_pool": ledger, "embed_shadow": root / "m1",
                "proxy_shadow": root / "m2"}, now=now)
            kinds = {a["kind"] for a in report["alerts"]}
            self.assertIn("auth_errors", kinds)
            self.assertIn("rate_limited", kinds)
            self.assertIn("outcome_unknown", kinds)
            summary = report["free_pool"]["summary"]
            self.assertEqual(summary["auth_errors"], 3)
            self.assertEqual(summary["rate_limited"], 5)
            self.assertAlmostEqual(summary["outcome_unknown_ratio"],
                                   4 / 12, places=3)
            self.assertIsNotNone(summary["last_ts"])
            self.assertNotIn(CANARY, json.dumps(report))

    def test_healthy_baseline_no_new_alerts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "free-pool.toml"
            config.write_text("")
            ledger = root / "free.sqlite3"
            db = sqlite3.connect(ledger)
            db.execute("CREATE TABLE calls (ts REAL, provider TEXT, "
                       "status INTEGER, latency_ms INTEGER, "
                       "tokens_in INTEGER, tokens_out INTEGER, "
                       "outcome TEXT, error_kind TEXT)")
            db.execute("CREATE TABLE breakers (provider TEXT, "
                       "open_until TEXT)")
            now = time.time()
            db.executemany(
                "INSERT INTO calls VALUES (?,?,?,?,?,?,?,?)",
                [(now, "groq", 200, 10, 5, 5, "success", None)] * 6)
            db.commit()
            db.close()
            report = build_report(config, paths={
                "free_pool": ledger, "embed_shadow": root / "m1",
                "proxy_shadow": root / "m2"}, now=now)
            self.assertEqual(report["alerts"], [])


if __name__ == "__main__":
    unittest.main()
