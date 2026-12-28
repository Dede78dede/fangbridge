import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class T(unittest.TestCase):
 def test_no_new_chat_rule(self):
  hook=(ROOT/"hooks/budget_hook.py").read_text()
  self.assertNotIn("Budget STOP",hook)
  self.assertNotIn("chiedi sessione fresca",hook)
  self.assertIn("mai chiedere nuova chat",hook)
  self.assertIn("stessa sessione",hook)
 def test_soft_threshold_and_instructions(self):
  cfg=(ROOT/"config/budget-policy.toml").read_text()
  self.assertIn("interactive_session_cache_miss_cap = 250000",cfg)
  core=(ROOT/"instructions/fangbridge-core.md").read_text()
  self.assertIn("mai nuova sessione per budget",core)
  self.assertIn("solo wrapper headless",core)
if __name__=="__main__":unittest.main()
