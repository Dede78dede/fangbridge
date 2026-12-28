import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "hooks"))
from fangbridge.budget_policy import (  # noqa: E402
    BudgetLedger, UsageAccumulator, build_command, extract_usage, load_policy, make_plan,
    maybe_compress, write_alert, write_checkpoint)
import budget_hook  # noqa: E402


class BudgetPolicyTest(unittest.TestCase):
    def setUp(self):
        self.policy = load_policy(ROOT / "config" / "budget-policy.toml")
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.policy["ledger_path"] = str(base / "ledger.sqlite3")
        self.policy["checkpoint_dir"] = str(base / "ckpt")
        self.policy["alert_path"] = str(base / "alert.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_classify_routes(self):
        p = make_plan(self.policy, phase="f77", prompt="ricerca pubblica",
                      data_class="public")
        self.assertEqual((p.provider, p.model), ("openrouter", "openrouter/free"))
        p = make_plan(self.policy, phase="f77", prompt="analizza repo",
                      data_class="internal")
        self.assertEqual(p.model, "deepseek-v4-flash")
        p = make_plan(self.policy, phase="f77", prompt="decisione sicurezza")
        self.assertEqual((p.model, p.reasoning), ("deepseek-v4-pro", "high"))
        # internal mai free trial anche se richiesto explore_public
        p = make_plan(self.policy, phase="f77", prompt="x",
                      task_class="explore_public", data_class="secret")
        self.assertEqual((p.task_class, p.model),
                         ("execute", "deepseek-v4-pro"))

    def test_dynamic_scale_and_cap(self):
        p = make_plan(self.policy, phase="f77", prompt="fix",
                      used_cache_miss=40000)
        self.assertEqual(p.scale, 0.5)
        self.assertLess(p.max_turns, 8)
        p = make_plan(self.policy, phase="f77", prompt="fix",
                      used_cache_miss=50000)
        self.assertFalse(p.allowed)
        p = make_plan(self.policy, phase="f77", prompt="fix",
                      used_cache_miss=50000, override=True)
        self.assertTrue(p.allowed)

    def test_usage_ledger_alert_checkpoint_no_prompt(self):
        usage = extract_usage({"event": {"usage": {
            "prompt_tokens": 1000, "prompt_cache_hit_tokens": 700,
            "completion_tokens": 50}}})
        self.assertEqual(usage["cache_miss"], 300)
        ledger = BudgetLedger(self.policy["ledger_path"])
        totals = ledger.record(
            phase="f77", session="s", task_class="execute",
            data_class="internal", provider="deepseek",
            model="deepseek-v4-pro",
            usage={**usage, "cache_miss": 50000}, outcome="simulate")
        ledger.close()
        plan = make_plan(self.policy, phase="f77", prompt="fix")
        alert = write_alert(self.policy, plan, totals)
        self.assertEqual(alert["threshold"], 1.0)
        ckpt = write_checkpoint(self.policy, plan, prompt="prompt segreto x",
                                outcome="simulate", totals=totals,
                                summary="api_key=abc123 ok")
        text = ckpt.read_text()
        self.assertNotIn("prompt segreto", text)
        self.assertNotIn("abc123", text)
        self.assertEqual(oct(ckpt.stat().st_mode)[-3:], "600")

    def test_compression_and_command(self):
        prompt = "\n".join(["riga"] * 4000 + ["FATAL quota"])
        plan = make_plan(self.policy, phase="f77", prompt=prompt)
        self.assertTrue(plan.compress_prompt)
        text, meta = maybe_compress(prompt, plan)
        self.assertTrue(meta["compressed"])
        self.assertIn("FATAL", text)
        cmd = build_command(plan, "fix")
        self.assertIn("--max-turns", cmd)
        self.assertIn("--max-tool-calls", cmd)
        self.assertIn("stream-json", cmd)

    def test_usage_accumulator_turns_metadata_and_overrides(self):
        acc = UsageAccumulator()
        acc.add({"type": "provider_request_receipt", "receipt": {
            "request_id": "r1", "usage": {"input_tokens": 100,
            "prompt_cache_hit_tokens": 60, "prompt_cache_miss_tokens": 40,
            "output_tokens": 5}}})
        acc.add({"type": "turn_usage", "turn": 1, "input_tokens": 100,
                 "prompt_cache_hit_tokens": 60,
                 "prompt_cache_miss_tokens": 40, "output_tokens": 5})
        acc.add({"type": "turn_usage", "turn": 2, "input_tokens": 120,
                 "prompt_cache_hit_tokens": 90,
                 "prompt_cache_miss_tokens": 30, "output_tokens": 7})
        self.assertEqual(acc.totals()["cache_miss"], 70)
        acc.add({"type": "metadata", "meta": {"input_tokens": 220,
                 "prompt_cache_hit_tokens": 150,
                 "prompt_cache_miss_tokens": 70, "output_tokens": 12}})
        self.assertEqual(acc.totals()["input_tokens"], 220)
        plan = make_plan(self.policy, phase="v2", prompt="x",
                         task_class="execute", max_turns_override=6,
                         max_tool_calls_override=16)
        self.assertEqual((plan.max_turns, plan.max_tool_calls), (6, 16))

    def test_hook_soft_cap(self):
        # policy reale su disco: usa ledger temporaneo via monkeypatch load
        orig = budget_hook.__dict__.get("load_policy")
        import fangbridge.budget_policy as bp
        real_load = bp.load_policy
        self.policy["interactive_session_cache_miss_cap"]=20000
        bp.load_policy = lambda *a, **k: self.policy
        try:
            out = budget_hook.handle({
                "session_id": "sess1",
                "usage": {"input_tokens": 60000, "cache_hit_tokens": 0}})
            self.assertIsNone(out)
            out = budget_hook.handle({"session_id": "sess1",
                                      "text": "continua"})
            self.assertIn("Budget soft 100%", out["text"]); self.assertIn("stessa sessione", out["text"]); self.assertNotIn("sessione fresca", out["text"])
        finally:
            bp.load_policy = real_load
            if orig:
                budget_hook.load_policy = orig


if __name__ == "__main__":
    unittest.main()
