import json,sys,unittest
from pathlib import Path
sys.path.insert(0,"src")
from fangbridge.gap_check import gap_report
class T(unittest.TestCase):
 def test_pins_and_registry(self):
  pins=json.loads(Path("config/p1-pins.json").read_text())
  for k in ("freelm","jscpd","markitdown","kokoro"):self.assertIn(k,pins)
  self.assertEqual(pins["kokoro"]["status"],"blocked")
 def test_gap_isolated(self):
  gaps={g["id"]:g for g in gap_report()["gaps"]}
  self.assertIn("jscpd",gaps);self.assertFalse(gap_report()["resident_daemon"])
 def test_wrappers_no_daemon(self):
  for n in ("fang-jscpd","fang-markitdown","fang-freelm","fang-kokoro"):
   self.assertTrue(Path("scripts",n).exists())
if __name__=="__main__":unittest.main()
