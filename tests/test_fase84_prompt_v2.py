import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class T(unittest.TestCase):
 def test_prompt_compact_exact(self):
  t=(ROOT/"docs/prompt-autoanalisi-codewhale-v2.md").read_text()
  self.assertLess(len(t),1800)
  for s in ("max 4 turni","max 6 tool totali","18k cache-miss","fang-discover audit","mcp_Engram_engram_save","fang-arxiv search","fang-semgrep-local","meta-router shadow"):
   self.assertIn(s,t)
 def test_no_stale_limits(self):
  t=(ROOT/"docs/prompt-autoanalisi-codewhale-v2.md").read_text()
  self.assertNotIn("max 16 tool",t); self.assertNotIn("scegli solo 2",t)
if __name__=="__main__": unittest.main()
