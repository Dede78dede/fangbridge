import json, os, stat, sys, threading, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src")); sys.path.insert(0,str(ROOT/"mcp-servers"))
from fangbridge.orchestrator_contract import (ConcurrencyGate, Deadline,
    RecursiveBudget, normalize_orch_response, validate_orch_request)
from fangbridge.memory_storage import data_lifecycle_gate, secure_db_permissions

class R3Residual(unittest.TestCase):
 def test_budget_naming_and_calls(self):
  b,w=RecursiveBudget.from_legacy(max_depth=99)
  self.assertEqual(b.max_subtasks,3); self.assertTrue(w)
  self.assertEqual(b.synthesis_attempts(calls_used=4),2)
  b2,_=RecursiveBudget.from_legacy(max_subtasks=1,max_calls=2)
  self.assertEqual(b2.synthesis_attempts(calls_used=2),0)
 def test_deadline_cancel_and_gate(self):
  d=Deadline(10); self.assertFalse(d.should_stop()); d.cancel()
  self.assertEqual(d.status(),"cancelled")
  g=ConcurrencyGate(1); self.assertTrue(g.acquire()); self.assertFalse(g.acquire(0))
  g.release(); self.assertTrue(g.acquire()); g.release()
 def test_orch_contract_validation_normalize(self):
  self.assertEqual(validate_orch_request("x","t",[],{"x"})["error"],"invalid_request")
  self.assertEqual(validate_orch_request("no","t",{},{"x"})["error"],"unknown_orchestrator")
  ok=normalize_orch_response({"result":{"content":[{"text":'{"a":1}'}]}})
  self.assertEqual(ok,{"a":1})
  bad=normalize_orch_response({"error":{"code":-32601,"message":"Unknown"}})
  self.assertEqual(bad["error"],"orchestrator_error")
 def test_meta_recursive_budget_deadline_schema(self):
  text=(ROOT/"mcp-servers/fangbridge_meta_router.py").read_text()
  for needle in ("max_subtasks","outcome_unknown","orchestrator_busy",
                 "deprecated alias","budget.as_dict"):
   self.assertIn(needle,text)
  mgr=(ROOT/"mcp-servers/fangbridge_orchestrator_manager.py").read_text()
  self.assertIn("Evict outside _lock",mgr); self.assertNotIn("shell=True",mgr)
  orch=(ROOT/"mcp-servers/fangbridge_orchestrator.py").read_text()
  self.assertIn("run_bounded",orch); self.assertIn("skipped_deadline",orch)
class R4Residual(unittest.TestCase):
 def test_secure_permissions_dry_apply_symlink_owner(self):
  import tempfile
  with tempfile.TemporaryDirectory() as td:
   home=Path(td); db=home/".engram/engram.db"; db.parent.mkdir(parents=True)
   db.write_bytes(b"synthetic"); os.chmod(db,0o664)
   dry=secure_db_permissions(home)
   self.assertEqual(stat.S_IMODE(db.stat().st_mode),0o664)
   applied=secure_db_permissions(home,dry_run=False)
   self.assertEqual(stat.S_IMODE(db.stat().st_mode),0o600)
   self.assertTrue(any(e["applied"] for e in applied["entries"]))
   link=home/".deepseek/data/memory.db"; link.parent.mkdir(parents=True)
   link.symlink_to(db)
   r=secure_db_permissions(home,dry_run=False)
   self.assertTrue(any(e.get("error")=="symlink_refused" for e in r["entries"]))
   wrong=secure_db_permissions(home,dry_run=False,expected_uid=os.getuid()+9999)
   self.assertTrue(any(e.get("error")=="owner_mismatch_refused" for e in wrong["entries"]))
 def test_lifecycle_gate_never_performs(self):
  self.assertFalse(data_lifecycle_gate("merge")["allowed"])
  self.assertFalse(data_lifecycle_gate("purge",explicit_gate=True)["allowed"])
  ok=data_lifecycle_gate("merge",explicit_gate=True,backup_verified=True,
      rollback_plan="restore backup",evidence={"counts":{"a":1}})
  self.assertTrue(ok["allowed"]); self.assertFalse(ok["performed"])
  self.assertTrue(data_lifecycle_gate("chmod_personal_db",explicit_gate=True)["allowed"])
if __name__=="__main__": unittest.main()
