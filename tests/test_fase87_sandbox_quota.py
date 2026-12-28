import unittest
from fangbridge.quota_planner import quota_plan,sandbox_profile
class T(unittest.TestCase):
 def test_internal_no_free(self):
  r=quota_plan("internal"); self.assertEqual(r["free"],[]); self.assertFalse(r["paid_fallback"])
 def test_public_quota_degrade(self):
  r=quota_plan("public",used={"openrouter-free":999}); self.assertNotIn("openrouter-free",r["available"]); self.assertEqual(r["retry_max"],1)
 def test_sandbox_profiles(self):
  self.assertFalse(sandbox_profile("osservazione")["write"]); self.assertEqual(sandbox_profile("controllato")["destructive"],"ask")
if __name__=="__main__": unittest.main()
