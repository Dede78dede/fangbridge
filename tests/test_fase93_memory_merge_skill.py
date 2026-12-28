import sqlite3,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,"src")
from fangbridge.memory_merge import plan,apply_copy
from fangbridge.skill_registry import scan_skill,SkillRegistry
def db(path,rows):
 c=sqlite3.connect(path);c.execute("CREATE TABLE memories(id TEXT PRIMARY KEY,content TEXT,topic_key TEXT)")
 c.executemany("INSERT INTO memories VALUES(?,?,?)",rows);c.commit();c.close()
class T(unittest.TestCase):
 def test_merge_copy_additive_conflict_no_delete(self):
  with tempfile.TemporaryDirectory() as d:
   d=Path(d);db(d/"s.db",[("1","a","t"),("2","b","t"),("3","c",None)])
   db(d/"t.db",[("9","a","t")])
   self.assertEqual(plan(d/"s.db",d/"t.db")["new_by_hash"],2)
   r=apply_copy(d/"s.db",d/"t.db",d/"out.db")
   self.assertEqual((r["inserted"],r["after_rows"],r["integrity"]),(2,3,"ok"))
   c=sqlite3.connect(d/"t.db");self.assertEqual(c.execute("select count(*) from memories").fetchone()[0],1);c.close()
 def test_skill_derived_tags_search(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"SKILL.md";p.write_text("---\nname: memory-search\ndescription: Search episodic memory and recall decisions\n---\nBody")
   m=scan_skill(p);self.assertIn("memory",m.tags)
   self.assertEqual(SkillRegistry([m]).search("recall decisions")[0]["id"],"memory-search")
 def test_cache_trust_version_present(self):
  t=Path("mcp-servers/fangbridge_meta_router.py").read_text()
  self.assertIn("trust-policy-registry",t)
if __name__=="__main__":unittest.main()
