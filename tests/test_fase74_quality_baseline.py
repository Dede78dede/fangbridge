import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.quality_baseline import scan_file, scan_paths

FIXTURE = '''
import subprocess
from typing import Any

def f(x):
    try:
        subprocess.run(["ls"], shell=True)
    except:
        pass
    try:
        subprocess.run(["ls"], timeout=5)
    except Exception:
        pass
    return x  # type: ignore

def g(x: int) -> int:
    return x
'''


class TestFase74(unittest.TestCase):
    def test_counts_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mod.py"
            path.write_text(FIXTURE)
            counts = scan_file(path)
            self.assertEqual(counts["except_bare"], 1)
            self.assertEqual(counts["except_broad"], 1)
            self.assertEqual(counts["except_pass"], 2)
            self.assertEqual(counts["subprocess_calls"], 2)
            self.assertEqual(counts["subprocess_no_timeout"], 1)
            self.assertEqual(counts["subprocess_shell_true"], 1)
            self.assertEqual(counts["functions_unannotated"], 1)
            self.assertEqual(counts["type_ignore"], 1)
            result = scan_paths([Path(tmp)])
            self.assertEqual(result["totals"]["files"], 1)
            self.assertIn(str(path), result["flagged_files"])

    def test_unparseable_counted_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.py"
            path.write_text("def broken(:\n")
            self.assertEqual(scan_file(path)["unparseable"], 1)

    def test_lotto_fix_files_clean(self):
        # Lotto Fase74: bare azzerato nel canary, timeout wikillm presenti.
        canary = (ROOT / "scripts/fang-fase70-canary-mcp.py").read_text()
        self.assertNotIn("\n    except:", canary)
        wikillm = scan_file(ROOT / "src/fangbridge/core/wikillm.py")
        self.assertEqual(wikillm["subprocess_no_timeout"], 0)


if __name__ == "__main__":
    unittest.main()
