import json, subprocess, sys, tarfile, tempfile, threading, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from fangbridge.restore_drill import create_backup, restore_backup, run_drill
from fangbridge.soak import percentile, run_soak

class R8(unittest.TestCase):
 def test_percentile_bounds(self):
  self.assertEqual(percentile([10],95),10)
  self.assertEqual(percentile([0,100],50),50)
  self.assertIsNone(percentile([],95))
 def test_soak_deadline_cancel_failures(self):
  ticks=iter(range(1000))
  r=run_soak(lambda i:{"success":i!=2},duration_s=0.01,interval_s=0,max_iterations=3,clock=lambda: next(ticks)*0.001,sleep=lambda _: None)
  self.assertEqual((r["iterations"],r["failures"]),(3,1))
  ev=threading.Event(); ev.set()
  r=run_soak(lambda i:{"success":True},duration_s=10,interval_s=0,cancel_event=ev)
  self.assertEqual(r["iterations"],0); self.assertTrue(r["cancelled"])
 def test_restore_drill_synthetic_and_traversal(self):
  r=run_drill(); self.assertTrue(r["ok"]); self.assertFalse(r["real_data_touched"])
  with tempfile.TemporaryDirectory() as td:
   root=Path(td); evil=root/"evil.tar.gz"
   with tarfile.open(evil,"w:gz") as tar:
    info=tarfile.TarInfo("../escape.txt"); data=b"x"; info.size=1
    import io; tar.addfile(info,io.BytesIO(data))
   with self.assertRaises(ValueError):
    restore_backup(evil,root/"out")
 def test_e2e_offline_script(self):
  proc=subprocess.run([sys.executable,str(ROOT/"scripts/fang-e2e-check"),"--json"],
      capture_output=True,text=True,timeout=60,cwd=ROOT)
  self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
  result=json.loads(proc.stdout)
  self.assertTrue(result["ok"]); self.assertFalse(result["network"])
  self.assertFalse(result["codewhale"])
  self.assertGreaterEqual(len(result["checks"]),8)
if __name__=="__main__": unittest.main()
