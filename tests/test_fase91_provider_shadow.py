import sys,unittest
sys.path.insert(0,"src")
from fangbridge.provider_shadow import *
class T(unittest.TestCase):
 def test_status_blocked_without_keys(self):
  s=status(set()); self.assertFalse(s["providers"]["inferway"]["key_present"])
  self.assertIn("NON TEE",s["providers"]["malibu"]["privacy"])
 def test_request_stream_usage(self):
  r=build_request("inferway","ciao"); self.assertTrue(r["body"]["stream_options"]["include_usage"])
 def test_late_commit_error(self):
  self.assertFalse(parse_response("inferway",{"error":"quota"})["ok"])
 def test_eval_mock(self):
  answers=iter(['{"ok":true,"n":42}',"","102","Il gatto dorme."])
  def tr(req):
   c=next(answers); m={"content":c}
   if not c:m["tool_calls"]=[{"function":{"name":"echo"}}]
   return {"choices":[{"message":m}],"usage":{"total_tokens":1}}
  self.assertEqual(run_eval("malibu",tr)["passed"],4)
if __name__=="__main__":unittest.main()
