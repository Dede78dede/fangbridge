import subprocess, sys, tomllib, unittest, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class Packaging(unittest.TestCase):
 def test_pyproject_core_stdlib_and_src_package(self):
  d=tomllib.loads((ROOT/"pyproject.toml").read_text())
  self.assertEqual(d["project"]["dependencies"],[])
  self.assertEqual(d["project"]["requires-python"],">=3.12")  # Fase220
  self.assertEqual(d["tool"]["setuptools"]["packages"]["find"]["where"],["src"])
  self.assertIn("Apache License",(ROOT/"LICENSE").read_text()); self.assertIn("Version 2.0",(ROOT/"LICENSE").read_text())
  self.assertIn("Copyright 2026 Andrea",(ROOT/"NOTICE").read_text()); self.assertIn("Apache-2.0",(ROOT/"README.md").read_text())
  self.assertEqual(d["project"]["license"],"Apache-2.0"); self.assertEqual(d["project"]["authors"],[{"name":"Andrea"}])
  self.assertTrue((ROOT/"MANIFEST.in").exists())
  self.assertIn("exclude docs/local-network-monitor.md",(ROOT/"MANIFEST.in").read_text())
 def test_ci_vnext_cohesion_secret_wheel(self):
  ci=(ROOT/".github/workflows/ci.yml").read_text()
  for needle in ("test_fase122","test_fase126","fang-cohesion-check",
                 "fang-leak-scan","fangbridge/__init__.py","mypy src/fangbridge"):
   self.assertIn(needle,ci)
 def test_leak_scan_changed_clean(self):
  proc=subprocess.run([sys.executable,str(ROOT/"scripts/fang-leak-scan"),"--ref","HEAD"],
      capture_output=True,text=True,timeout=30,cwd=ROOT)
  self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
 def test_mypy_ratchet_named(self):
  text=(ROOT/"pyproject.toml").read_text()
  self.assertIn("vNext R7 ratchet",text)
  for mod in ("kaprekar_rag","discrete_opt","public_research"):
   self.assertIn(mod,text)
  self.assertNotIn("fangbridge.skill_registry",text)
if __name__=="__main__": unittest.main()
