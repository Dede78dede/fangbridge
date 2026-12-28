import json, subprocess, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src")); sys.path.insert(0,str(ROOT/"hooks"))
from fangbridge.budget_policy import cost_time_gate, load_policy, peak_cost_status
import budget_hook
class PeakCostTest(unittest.TestCase):
    def setUp(self):
        self.policy=load_policy(ROOT/"config/budget-policy.toml")
        # Ban storico Fase90 revocato da operator 2026-12-25: fixture esplicita
        # per provare meccanismo senza dipendere da config live stale.
        self.policy["codewhale_ban"]={"enabled":True,"until":"2026-12-26T00:00:00+01:00","reason":"fixture"}
    def test_peak_rome_winter_weekend_holiday(self):
        s=peak_cost_status(self.policy,provider="deepseek",model="deepseek-v4-pro",now="2026-12-25T03:35:00+01:00")
        self.assertTrue(s["is_peak"] and s["applies"])
        self.assertEqual(s["local_windows_today"],["02:00-05:00","07:00-11:00"])
        s=peak_cost_status(self.policy,provider="deepseek",model="deepseek-v4-pro",now="2026-12-26T03:35:00+01:00")
        self.assertFalse(s["is_peak"])
        p=dict(self.policy); p["peak_pricing"]=dict(self.policy["peak_pricing"],chinese_public_holidays=["2026-12-25"])
        self.assertFalse(peak_cost_status(p,provider="deepseek",model="x",now="2026-12-25T03:35:00+01:00")["is_peak"])
    def test_dst_and_free_openrouter(self):
        s=peak_cost_status(self.policy,provider="deepseek",model="deepseek-v4-pro",now="2026-07-01T03:30:00+02:00")
        self.assertTrue(s["is_peak"]); self.assertEqual(s["local_windows_today"][0],"03:00-06:00")
        s=peak_cost_status(self.policy,provider="openrouter",model="openrouter/free",now="2026-12-25T03:35:00+01:00")
        self.assertTrue(s["is_peak"]); self.assertFalse(s["applies"])
    def test_gate_ban_peak_overrides(self):
        g=cost_time_gate(self.policy,provider="deepseek",model="deepseek-v4-pro",now="2026-12-25T03:35:00+01:00")
        self.assertTrue(g["blocked"] and g["codewhale_ban"]["active"])
        g=cost_time_gate(self.policy,provider="deepseek",model="deepseek-v4-pro",now="2026-12-25T03:35:00+01:00",allow_peak=True,revoke_ban=True)
        self.assertTrue(g["allowed"])
        g=cost_time_gate(self.policy,provider="openrouter",model="openrouter/free",now="2026-12-26T03:35:00+01:00")
        self.assertTrue(g["allowed"] and not g["codewhale_ban"]["active"])
    def test_wrapper_plan_blocks_without_codewhale(self):
        r=subprocess.run([str(ROOT/"scripts/fang-codewhale-budget"),"plan","--phase","fase90-test","--prompt","fix","--at","2026-12-25T03:35:00+01:00"],text=True,capture_output=True,timeout=20)
        self.assertEqual(r.returncode,3); self.assertIn("COSTO ELEVATO",r.stderr)
        self.assertTrue(json.loads(r.stdout)["cost_time"]["blocked"])
    def test_launcher_dry_run_warns_no_version_exec(self):
        text=(ROOT/"scripts/fangbridge-launcher").read_text()
        self.assertNotIn('"$CODEWHALE" --version',text)
        r=subprocess.run([str(ROOT/"scripts/fangbridge-launcher"),"--dry-run"],text=True,capture_output=True,timeout=20)
        self.assertEqual(r.returncode,0); self.assertIn("DRY-RUN",r.stdout)
    def test_hook_warning(self):
        out=budget_hook.handle({"session_id":"fase90","text":"ciao"},now="2026-12-25T03:35:00+01:00")
        self.assertIn("COSTO ELEVATO",out["text"])
if __name__=="__main__": unittest.main()
