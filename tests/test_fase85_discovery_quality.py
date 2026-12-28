import unittest
from fangbridge.discovery_quality import memory_budget,skill_quality
from fangbridge.skill_registry import SkillManifest
def m(i,desc="descrizione utile e sufficientemente lunga",tags=("budget",),risks=()):
 return SkillManifest(id=i,name=i,description=desc,path="/tmp/x",version="1",sha256=i*8,provenance="local",tags=tags,trusted=not risks,risk_flags=risks)
class T(unittest.TestCase):
 def test_skill_quality_flags(self):
  r=skill_quality([m("a"),m("a"),m("b",desc="corta",tags=(),risks=("injection:x",))])
  self.assertEqual(r["duplicate_names"],{"a":2}); self.assertGreaterEqual(r["issue_count"],3)
 def test_memory_budget(self):
  r=memory_budget(); self.assertLessEqual(r["estimated_tokens"],800); self.assertTrue(r["ok"])
if __name__=="__main__": unittest.main()
