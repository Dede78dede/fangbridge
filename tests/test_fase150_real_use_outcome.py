import sqlite3, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, "src")
from fangbridge.real_use_outcome import checklist_markdown, dashboard, report_markdown

def _db(path, ddl, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path); c.execute(ddl)
    for r in rows: c.execute(f"INSERT INTO {ddl.split()[2].split(chr(40))[0]} VALUES({','.join('?'*len(r))})", r)
    c.commit(); c.close()

class T(unittest.TestCase):
    def _state(self, d):
        s = Path(d)
        _db(s/"codewhale-budget-ledger.sqlite3",
            "CREATE TABLE budget_usage(task_class TEXT,data_class TEXT,provider TEXT,model TEXT,cache_hit INT,cache_miss INT,output_tokens INT,outcome TEXT)",
            [("explore","internal","deepseek","deepseek-v4-flash",100,1000,100,"ok"),
             ("explore","internal","deepseek","deepseek-v4-flash",0,20000,0,"simulate")])
        _db(s/"outcome-ab.sqlite3",
            "CREATE TABLE outcomes(experiment TEXT,variant TEXT,route TEXT,provider TEXT,model TEXT,data_class TEXT,cache_miss INT,output_tokens INT,latency_ms REAL,quality REAL,outcome TEXT,critical INT,source TEXT)",
            [("uso-reale","control","pro","deepseek","deepseek-v4-pro","internal",1000,100,5000,1.0,"ok",0,"operator-session"),
             ("dsh","treatment","dsh_shadow","dsh","deepseek-v4-flash","public",0,0,9000,None,"ok",0,"dsh-shadow"),
             ("uso-reale","treatment","dsh_shadow","","","public",0,0,0,1.0,"skip",0,"operator-session")])
        _db(s/"lazy-executor/lazy-executor.sqlite3",
            "CREATE TABLE outcomes(component TEXT,proposer TEXT,data_class TEXT,decision TEXT,outcome TEXT,latency_ms REAL,ram_peak_mb REAL,memory_peak_mb REAL,critical INT)",
            [("cohesion-check","llm","internal","admit_lazy_one_at_a_time","ok",400,10,10,0),
             ("synthetic-ram-probe","user","internal","admit_lazy_one_at_a_time","timeout_outcome_unknown",1000,68,68,1)])
        return s
    def test_validity_and_readiness(self):
        with tempfile.TemporaryDirectory() as d:
            state=self._state(d); rep = dashboard(state)
            self.assertEqual(rep["budget"]["valid"], 1)
            self.assertEqual(rep["budget"]["invalid_simulate_correction"], 1)
            self.assertEqual(rep["executor"]["valid_non_synthetic"], 1)
            # skip dichiarato tracciato ma non campione valido/promozione
            self.assertEqual(rep["outcome_ab"]["total"], 3)
            self.assertEqual(rep["outcome_ab"]["valid"], 2)
            dsh = rep["promotion_readiness"][2]
            self.assertFalse(dsh["eligible"])
            self.assertTrue(any("UNKNOWN" in b for b in dsh["blockers"]))
            # costo DSH senza usage = UNKNOWN, non 0
            self.assertIsNone(rep["outcome_ab"]["by_route"]["dsh_shadow"]["cost_usd_est_total"])
            self.assertIn("25 campioni", checklist_markdown())
            self.assertIn("Fase150", report_markdown(state))
    def test_empty_state(self):
        with tempfile.TemporaryDirectory() as d:
            rep = dashboard(Path(d))
            self.assertEqual(rep["outcome_ab"]["total"], 0)
            self.assertTrue(all(not r["eligible"] for r in rep["promotion_readiness"]))
if __name__ == "__main__": unittest.main()
