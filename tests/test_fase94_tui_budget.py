import importlib.util,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,"src")
spec=importlib.util.spec_from_file_location("budget_hook","hooks/budget_hook.py")
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class T(unittest.TestCase):
 def test_thresholds_declared(self):
  t=Path("hooks/budget_hook.py").read_text()
  for s in ("budget_checkpoint_","warn 90%","Budget soft 100%","70/90/100%","mai chiedere nuova chat"):self.assertIn(s,t)
  self.assertNotIn("Budget STOP",t);self.assertNotIn("chiedi sessione fresca",t)
 def test_launcher_contract_loopback(self):
  sys.path.insert(0,"src")
  from fangbridge.launcher_contract import dashboard as dashboard_contract
  d=dashboard_contract();self.assertIn("127.0.0.1",str(d))
 def test_quota_internal_never_free(self):
  from fangbridge.quota_planner import quota_plan
  self.assertEqual(quota_plan("internal")["free"],[])
if __name__=="__main__":unittest.main()
