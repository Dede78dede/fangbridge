import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.budget_policy import (  # noqa: E402
    append_wrapper_metrics, estimate_cost_usd, load_policy, make_plan)
from fangbridge.lazy_executor import shortlist  # noqa: E402
from fangbridge.lazy_integration import partition, partition_markdown  # noqa: E402


class Fase141ProAutoanalysis(unittest.TestCase):
    def setUp(self):
        self.policy = load_policy(ROOT / "config" / "budget-policy.toml")
        self.prompt = "# Prompt autoanalisi profonda\n" + "x\n" * 500

    def test_pro_plan_defaults_realistic_output(self):
        plan = make_plan(self.policy, phase="fase141", prompt=self.prompt,
                         task_class="execute", data_class="internal",
                         prompt_source="file",
                         prompt_name="PROMPT-AUTOANALISI-PROFONDA.md")
        self.assertEqual(plan.model, "deepseek-v4-pro")
        self.assertEqual(plan.reasoning, "low")
        self.assertEqual(plan.cap_cache_miss, 35000)
        self.assertEqual(plan.target_output_tokens, 8000)
        self.assertEqual(plan.max_output_tokens, 12000)
        self.assertEqual(plan.max_turns, 6)
        self.assertEqual(plan.max_total_tool_calls, 8)
        self.assertEqual(plan.compression_mode, "never")

    def test_cost_estimate_pro_and_unknown(self):
        usage = {"cache_miss": 1000000, "cache_hit": 1000000,
                 "output_tokens": 1000000}
        cost = estimate_cost_usd(self.policy, provider="deepseek",
                                 model="deepseek-v4-pro", usage=usage)
        self.assertAlmostEqual(cost["estimated_usd"], 0.66 + 0.022 + 1.98)
        peak = estimate_cost_usd(self.policy, provider="deepseek",
                                 model="deepseek-v4-pro", usage=usage,
                                 peak_multiplier=2.0)
        self.assertAlmostEqual(peak["estimated_usd"],
                               2 * cost["estimated_usd"])
        unknown = estimate_cost_usd(self.policy, provider="x", model="y",
                                    usage=usage)
        self.assertIsNone(unknown["estimated_usd"])

    def test_append_wrapper_metrics_idempotent(self):
        plan = make_plan(self.policy, phase="fase141", prompt=self.prompt,
                         task_class="execute", data_class="internal",
                         prompt_source="file")
        usage = {"input_tokens": 10, "cache_hit": 4, "cache_miss": 6,
                 "output_tokens": 3, "reasoning_tokens": 1}
        cost = estimate_cost_usd(self.policy, provider=plan.provider,
                                 model=plan.model, usage=usage)
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "r.md"
            report.write_text("## Metriche\nUNKNOWN\n")
            for _ in range(2):
                out = append_wrapper_metrics(
                    report, plan=plan, usage=usage,
                    metrics={"turns_observed": 6,
                             "tool_calls_observed": 5},
                    elapsed_s=12.5, cost=cost, stopped=False,
                    stop_reasons=[], compression={"mode": "never",
                    "chars_in": 10, "chars_out": 10,
                    "exact_original": True})
            text = report.read_text()
            self.assertTrue(out["ok"])
            self.assertEqual(text.count("Metriche wrapper (autoritative)"), 1)
            self.assertIn("deepseek-v4-pro", text)
            self.assertIn("costo stimato USD", text)

    def test_partition_markdown_complete(self):
        part = partition()
        md = partition_markdown()
        self.assertTrue(part["sum_ok"])
        self.assertEqual(sum(part["counts"].values()),
                         part["catalog_entries"])
        for row in part["rows"]:
            self.assertIn(f"| {row['id']} | {row['autonomy_class']} |", md)
        self.assertEqual(md.count("\n| "), part["catalog_entries"] + 1)

    def test_shortlist_data_class_explicit(self):
        public = shortlist("ricerca paper arxiv", data_class="public")
        self.assertEqual(public["data_class"], "public")
        self.assertTrue(public["admitted"])
        self.assertEqual(public["admitted"][0]["id"], "arxiv-subset")
        internal = shortlist("ricerca paper arxiv", data_class="internal")
        self.assertEqual(internal["data_class"], "internal")
        if not internal["admitted"]:
            self.assertIn("--data-class public", internal["hint"])


if __name__ == "__main__":
    unittest.main()
