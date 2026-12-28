import sys, unittest
sys.path.insert(0,"src")
from fangbridge.real_use_outcome import REAL_TASKS, session_pack_markdown
class T(unittest.TestCase):
 def test_pack(self):
  self.assertEqual(len(REAL_TASKS),10)
  self.assertTrue(all(t["data_class"]=="public" for t in REAL_TASKS if t["route"] in {"free_public","dsh_shadow"}))
  s=session_pack_markdown()
  for x in ["Domande minime","Rubrica qualita","frontend-session-reale","dsh-public-compare-opzionale","Nessun outcome registrato"]:
   self.assertIn(x,s)
if __name__=="__main__": unittest.main()
