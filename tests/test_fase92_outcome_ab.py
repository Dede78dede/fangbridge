import sqlite3,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,"src")
from fangbridge.outcome_ab import *
class T(unittest.TestCase):
 def test_variant_deterministic(self):self.assertEqual(ab_variant("e","t"),ab_variant("e","t"))
 def test_ledger_privacy_and_gate(self):
  with tempfile.TemporaryDirectory() as d:
   led=OutcomeLedger(Path(d)/"o.db");led.record(task="segreto prompt",route="flash",outcome="ok",quality=1)
   self.assertRaises(ValueError,led.record,task="x",route="free_public",outcome="ok",data_class="internal")
   rep=led.report();led.close()
   raw=(Path(d)/"o.db").read_bytes();self.assertNotIn(b"segreto prompt",raw)
   self.assertFalse(rep["promotion"]["eligible"])
 def test_import_budget_idempotent(self):
  with tempfile.TemporaryDirectory() as d:
   b=Path(d)/"b.db";c=sqlite3.connect(b);c.execute("CREATE TABLE budget_usage(phase TEXT,session TEXT,task_class TEXT,data_class TEXT,provider TEXT,model TEXT,cache_miss INT,output_tokens INT,outcome TEXT)")
   c.execute("INSERT INTO budget_usage VALUES('p','s','explore','internal','deepseek','deepseek-v4-flash',10,2,'ok')");c.commit();c.close()
   led=OutcomeLedger(Path(d)/"o.db");self.assertEqual(led.import_budget(b),1);self.assertEqual(led.import_budget(b),0);led.close()
if __name__=="__main__":unittest.main()
