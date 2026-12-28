import unittest
from fangbridge.launcher_contract import contract,dashboard
class T(unittest.TestCase):
 def test_contract_loopback_security(self):
  r=contract("controllato",7878,version="x",busy=False)
  self.assertEqual(r["bind"],"127.0.0.1"); self.assertFalse(r["security"]["lan"]); self.assertFalse(r["security"]["token_in_url"])
 def test_dashboard_readonly(self):
  r=dashboard(version="x",busy=False); self.assertTrue(r["read_only"]); self.assertTrue(r["discovery"]["ok"])
 def test_bad_profile(self):
  with self.assertRaises(ValueError): contract("nope")
if __name__=="__main__": unittest.main()
