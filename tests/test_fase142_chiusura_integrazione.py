import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/"src"))
from fangbridge.budget_policy import report_body_fingerprint, validate_report_file
from fangbridge.lazy_integration import (JUDGMENT_SLOTS, REPORT_SECTIONS,
    partition, report_skeleton, validate_report_skeleton)
class Fase142(unittest.TestCase):
    def judgments(self): return {k:"Giudizio breve basato su evidenze generate." for k in JUDGMENT_SLOTS}
    def test_skeleton_deterministic_complete(self):
        a=report_skeleton(); b=report_skeleton(); self.assertEqual(a,b)
        for s in REPORT_SECTIONS: self.assertIn(s,a)
        out=validate_report_skeleton(a); self.assertFalse(out["ok"])
        self.assertEqual(out["table_rows"],partition()["catalog_entries"])
        self.assertEqual(len(out["placeholders"]),len(JUDGMENT_SLOTS))
    def test_judgments_fill_and_word_limit(self):
        text=report_skeleton(judgments=self.judgments())
        self.assertTrue(validate_report_skeleton(text)["ok"])
        bad=self.judgments(); bad["verdetto"]="parola "*200
        with self.assertRaises(ValueError): report_skeleton(judgments=bad)
    def test_cli_skeleton_validate(self):
        with tempfile.TemporaryDirectory() as td:
            jf=Path(td)/"j.json"; rf=Path(td)/"r.md"
            jf.write_text(json.dumps(self.judgments()))
            out=subprocess.run([str(ROOT/"scripts/fang-lazy-select"),"skeleton","--judgments-file",str(jf)],capture_output=True,text=True,timeout=20)
            self.assertEqual(out.returncode,0,out.stderr); rf.write_text(out.stdout)
            val=subprocess.run([str(ROOT/"scripts/fang-lazy-select"),"validate-report","--report-file",str(rf)],capture_output=True,text=True,timeout=20)
            self.assertEqual(val.returncode,0,val.stdout+val.stderr)
            self.assertTrue(json.loads(val.stdout)["ok"])
    def test_stale_report_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            rf=Path(td)/"r.md"; rf.write_text(report_skeleton(judgments=self.judgments()))
            fp=report_body_fingerprint(rf)
            out=validate_report_file(rf,REPORT_SECTIONS,previous_fingerprint=fp)
            self.assertFalse(out["ok"]); self.assertTrue(out["stale"])

if __name__=="__main__": unittest.main()
