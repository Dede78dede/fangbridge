import json, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, "src")
from fangbridge.aci_plan_git import (ab_offline, edit_check, git_proposal,
                                     plan_template, search, validate_plan,
                                     view_file)
from fangbridge.cohesion_check import check as cohesion_check
from fangbridge.lazy_integration import partition, reconciliation

ROOT = Path(__file__).resolve().parents[1]

class T(unittest.TestCase):
    def test_view_search_caps_and_sensitive(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.py").write_text("\n".join(f"x{i}=1" for i in range(150)))
            (root / ".env").write_text("SECRET=1\n")
            v = view_file(root / "a.py", 1, 500)
            self.assertEqual(v["shown"], 100); self.assertTrue(v["truncated"])
            self.assertFalse(view_file(root / ".env")["ok"])
            s = search("x1", root, 500)
            self.assertLessEqual(s["hit_count"], 50)
            self.assertTrue(all(".env" not in h["path"] for h in s["hits"]))

    def test_edit_check_copy_lint_never_applies(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.py"; p.write_text("x = 1\n")
            bad = edit_check(p, "x = 1", "x = (")
            self.assertFalse(bad["ok"]); self.assertFalse(bad["applied"])
            self.assertEqual(p.read_text(), "x = 1\n")
            good = edit_check(p, "x = 1", "x = 2")
            self.assertTrue(good["ok"]); self.assertEqual(p.read_text(), "x = 1\n")
            self.assertFalse(edit_check(p, "assente", "y")["ok"])

    def test_plan_gate_operator(self):
        plan = plan_template("t")
        self.assertFalse(validate_plan(plan)["ready_to_act"])
        plan.update(objective="o", risks=["r"])
        plan["steps"] = [{"id": 1, "action": "a", "files": ["f"],
                          "verify": "v", "rollback": "r"}]
        self.assertFalse(validate_plan(plan)["ready_to_act"])
        plan["approval"]["operator_ok"] = True
        self.assertTrue(validate_plan(plan)["ready_to_act"])

    def test_git_proposal_never_auto(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "t@t"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)
            (root / "a.txt").write_text("a\n")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)
            (root / "a.txt").write_text("b\n")
            (root / "docs").mkdir()
            (root / "docs/local-network-monitor.md").write_text("p\n")
            prop = git_proposal(root)
            self.assertFalse(prop["auto_commit"]); self.assertFalse(prop["auto_push"])
            self.assertIn("a.txt", prop["committable"])
            self.assertTrue(prop["excluded_pinning"])

    def test_catalog_cohesion_ab(self):
        part = partition(ROOT)
        self.assertTrue(part["sum_ok"])
        entries = json.loads((ROOT / "config/tool-catalog.json")
                             .read_text())["entries"]
        self.assertEqual(part["catalog_entries"], len(entries))
        self.assertEqual(reconciliation(ROOT)["unmapped"], [])
        self.assertEqual(cohesion_check(ROOT)["findings"], [])
        ab = ab_offline(ROOT)
        self.assertTrue(ab["synthetic"])
        self.assertGreater(ab["view_reduction_pct"], 0)

if __name__ == "__main__":
    unittest.main()
