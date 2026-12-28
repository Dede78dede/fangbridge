import json, os, sqlite3, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.lazy_executor import (ExecutorLedger, admission, execute,
                                      shortlist)

SNAP = {"total_mb": 3420, "available_mb": 1899, "swap_used_mb": 455,
        "psi_memory": {"some_avg10": 0.0, "full_avg10": 0.0}}

class Fase137(unittest.TestCase):
    def test_admission_denies_blocked_shadow_mcp_unknown_secret_free(self):
        cases = [
            ("serena-readonly", "internal"), ("meta-router", "internal"),
            ("profile-matematica", "internal"), ("inventato", "internal"),
            ("exa-public", "secret"), ("exa-public", "internal"),
            ("profile-privilegiato", "internal"), ("engram-core", "internal"),
        ]
        for cid, dc in cases:
            step = admission(cid, data_class=dc, proposer="llm", root=ROOT)
            self.assertEqual(step["decision"], "deny", (cid, step))
        ok = admission("cohesion-check", data_class="internal",
                       proposer="llm", root=ROOT)
        self.assertEqual(ok["decision"], "admit_lazy_one_at_a_time")
        self.assertTrue(ok["allowlisted"])

    def test_xheavy_denied_without_operator_gate(self):
        step = admission("synthetic-ram-probe", synthetic_ram_mb=1000,
                         root=ROOT, ram_snapshot=SNAP)
        self.assertEqual(step["decision"], "deny")
        step = admission("synthetic-ram-probe", synthetic_ram_mb=1000,
                         allow_heavy=True, root=ROOT, ram_snapshot=SNAP)
        self.assertNotEqual(step["decision"], "deny")

    def test_reservation_heavy_one_at_a_time_and_release(self):
        with tempfile.TemporaryDirectory() as td:
            led = ExecutorLedger(Path(td) / "x.sqlite3")
            r1 = led.reserve("a", 500, 30, snap=SNAP)
            self.assertEqual(r1["decision"], "admit")
            r2 = led.reserve("b", 500, 30, snap=SNAP)
            self.assertEqual(r2["decision"], "deny")
            led.release(r1["reservation_id"])
            r3 = led.reserve("b", 500, 30, snap=SNAP)
            self.assertEqual(r3["decision"], "admit")
            led.release(r3["reservation_id"])
            self.assertEqual(led.active(), [])
            led.close()

    def test_synthetic_light_execute_fallback_ledger_privacy(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "x.sqlite3"
            out = execute("synthetic-ram-probe", query="segreto-query",
                          synthetic_ram_mb=16, synthetic_sleep=0.05,
                          timeout=10, root=ROOT, ledger_path=path,
                          use_scope=False)
            self.assertTrue(out["executed"], out)
            self.assertEqual(out["outcome"], "ok")
            self.assertTrue(out["reservation_released"])
            self.assertEqual(oct(path.stat().st_mode & 0o777), "0o600")
            db = sqlite3.connect(path)
            rows = db.execute("SELECT task_hash,component,outcome "
                              "FROM outcomes").fetchall()
            db.close()
            self.assertEqual(rows[0][1:], ("synthetic-ram-probe", "ok"))
            self.assertNotIn("segreto-query", json.dumps(rows))

    def test_synthetic_timeout_reaped_outcome_unknown(self):
        with tempfile.TemporaryDirectory() as td:
            out = execute("synthetic-ram-probe", synthetic_ram_mb=8,
                          synthetic_sleep=5, timeout=1, root=ROOT,
                          ledger_path=Path(td) / "x.sqlite3",
                          use_scope=False)
            self.assertEqual(out["outcome"], "timeout_outcome_unknown")
            self.assertLess(out["latency_ms"], 5000)
            self.assertTrue(out["reservation_released"])

    def test_shortlist_compact_admitted_only_hook(self):
        s = shortlist("paper arxiv ricerca", data_class="public", root=ROOT)
        self.assertLessEqual(len(s["hook_text"]), 700)
        for item in s["admitted"]:
            self.assertNotEqual(item["decision"], "deny")
            self.assertIn("fang-lazy-executor run", item["command"])

if __name__ == "__main__":
    unittest.main()
