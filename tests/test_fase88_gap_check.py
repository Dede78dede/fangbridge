import unittest
from fangbridge.gap_check import gap_report
class T(unittest.TestCase):
 def test_gaps_no_install(self):
  r=gap_report(which=lambda x: None); self.assertFalse(r["resident_daemon"])
  self.assertTrue(all(g["decision"] in ("opt_in","blocked_or_gap") for g in r["gaps"]))  # Fase95 isolati opt-in/blocked, mai daemon/core
  self.assertIn("kokoro",[g["id"] for g in r["gaps"]])
if __name__=="__main__": unittest.main()
