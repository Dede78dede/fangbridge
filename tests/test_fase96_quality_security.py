import json,sys,unittest
from pathlib import Path
class T(unittest.TestCase):
 def test_ci_sha_pinned(self):
  t=Path(".github/workflows/ci.yml").read_text()
  self.assertIn("actions/checkout@11d5960a326750d5838078e36cf38b85af677262",t)
  self.assertIn("actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065",t)
  self.assertNotIn("checkout@v",t);self.assertNotIn("setup-python@v",t)
 def test_locks_sbom(self):
  self.assertTrue(Path("requirements-dev.lock").exists())
  self.assertIn("--hash=sha256:",Path("requirements-dev.lock").read_text())
  sbom=json.loads(Path("sbom.json").read_text());self.assertEqual(sbom["bomFormat"],"CycloneDX")
 def test_no_resource_warning_opens(self):
  t=Path("tests/test_fase119_vnext_r2.py").read_text();self.assertNotIn("open(fake",t)
if __name__=="__main__":unittest.main()
