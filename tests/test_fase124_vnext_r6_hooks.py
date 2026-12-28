import json, os, sqlite3, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src")); sys.path.insert(0,str(ROOT/"hooks"))
from fangbridge.hook_runtime import (atomic_write_json, resource_snapshot,
    rotate_if_large, sqlite_ro, tail_jsonl)
from fangbridge.observability import build_report

class HookRuntime(unittest.TestCase):
 def test_atomic_tail_rotate_ro(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/"x.json"; self.assertTrue(atomic_write_json(p,{"a":1}))
   self.assertEqual(json.loads(p.read_text()),{"a":1})
   self.assertEqual(oct(p.stat().st_mode)[-3:],"600")
   log=Path(td)/"a.jsonl"
   log.write_text("\n".join(json.dumps({"i":i}) for i in range(100))+"\n")
   self.assertEqual([r["i"] for r in tail_jsonl(log,max_lines=2,max_bytes=200)],[98,99])
   self.assertTrue(rotate_if_large(log,10)); self.assertTrue((Path(td)/"a.jsonl.1").exists())
   missing=Path(td)/"no.db"
   with self.assertRaises(sqlite3.Error): sqlite_ro(missing)
   self.assertFalse(missing.exists())
 def test_resource_snapshot_no_subprocess(self):
  snap=resource_snapshot(); self.assertIn("ram_low",snap)
 def test_audit_rotation_suffix_bug_fixed(self):
  text=(ROOT/"hooks/audit_log.py").read_text()
  self.assertNotIn('with_suffix(".jsonl.1")',text.replace(
      '# with_suffix(".jsonl.1") raises ValueError: rotation never happened.',''))
  msg=(ROOT/"hooks/message_submit_hook.py").read_text()
  self.assertIn("tail_jsonl",msg); self.assertIn("sqlite_ro",msg)
  health=(ROOT/"hooks/health_refresh_hook.py").read_text()
  self.assertIn("Least-privilege env",health)
 def test_observability_bad_types_and_clamp(self):
  with tempfile.TemporaryDirectory() as td:
   cfg=Path(td)/"free-pool.toml"; cfg.write_text("")
   db=Path(td)/"ledger.sqlite3"; conn=sqlite3.connect(db)
   conn.execute("CREATE TABLE calls(ts REAL,status INT,outcome TEXT,error_kind TEXT,latency_ms TEXT,tokens_in TEXT,tokens_out TEXT,provider TEXT)")
   conn.execute("INSERT INTO calls VALUES(?,?,?,?,?,?,?,?)",
                (9999999999,200,"ok",None,"bad","x",None,"p"))
   conn.execute("CREATE TABLE breakers(provider TEXT,open_until REAL)")
   conn.commit(); conn.close()
   report=build_report(cfg,days=9999,paths={"free_pool":db,
       "embed_shadow":Path(td)/"no1","proxy_shadow":Path(td)/"no2"},
       now=9999999999)
   self.assertEqual(report["window_days"],90)
   self.assertIsNone(report["free_pool"]["summary"]["cost_eur"])
if __name__=="__main__": unittest.main()
