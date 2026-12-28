import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.budget_policy import (  # noqa: E402
    enforcement_reasons, load_policy, make_plan, maybe_compress,
    validate_report_file, validate_required_sections)


class Fase140PromptCompression(unittest.TestCase):
    def setUp(self):
        self.policy = load_policy(ROOT / "config" / "budget-policy.toml")
        self.long = "# Prompt autoanalisi profonda\n" + "\n".join(
            f"riga {i} Verdetto Formalizzazione Scenari Metriche"
            for i in range(900))

    def test_autoanalysis_prompt_file_never_exact_cap35(self):
        plan = make_plan(
            self.policy, phase="fase140", prompt=self.long,
            task_class="explore", data_class="internal",
            prompt_source="file",
            prompt_name="PROMPT-AUTOANALISI-PROFONDA-CODEWHALE-LAZY.md")
        self.assertEqual(plan.compression_mode, "never")
        self.assertEqual(plan.prompt_kind, "autoanalysis")
        self.assertEqual(plan.cap_cache_miss, 35000)
        self.assertEqual(plan.max_output_tokens, 12000)
        self.assertFalse(plan.compress_prompt)
        text, meta = maybe_compress(self.long, plan)
        self.assertEqual(text, self.long)
        self.assertTrue(meta["exact_original"])
        self.assertEqual(meta["chars_in"], meta["chars_out"])

    def test_generic_prompt_file_never_and_inline_auto_compresses(self):
        generic = "\n".join(["riga"] * 4000 + ["FATAL quota"])
        file_plan = make_plan(
            self.policy, phase="fase140", prompt=generic,
            task_class="explore", data_class="internal",
            prompt_source="file", prompt_name="task.md")
        self.assertEqual(file_plan.compression_mode, "never")
        self.assertEqual(maybe_compress(generic, file_plan)[0], generic)
        inline_plan = make_plan(
            self.policy, phase="fase140", prompt=generic,
            task_class="explore", data_class="internal")
        self.assertEqual(inline_plan.compression_mode, "auto")
        text, meta = maybe_compress(generic, inline_plan)
        self.assertTrue(meta["compressed"])
        self.assertTrue(meta["exact_retrieval_verified"])
        self.assertLess(len(text), len(generic))

    def test_reversible_refuses_lost_required_section(self):
        prompt = "\n".join([f"testo unico {i}" for i in range(4000)] + ["## Sezione critica finale"])
        plan = make_plan(
            self.policy, phase="fase140", prompt=prompt,
            task_class="explore", data_class="internal",
            compression_mode="reversible",
            required_sections=["Sezione critica finale"])
        text, meta = maybe_compress(prompt, plan)
        self.assertEqual(text, prompt)
        self.assertTrue(meta["compression_refused"])
        self.assertTrue(meta["exact_retrieval_verified"])
        self.assertEqual(
            meta["compressed_required_sections"]["missing"],
            ["Sezione critica finale"])

    def test_checklist_and_enforcement(self):
        sections = ["Verdetto", "Metriche"]
        self.assertFalse(validate_required_sections("## Verdetto", sections)["ok"])
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.md"
            report.write_text("## Verdetto\nok\n## Metriche\nUNKNOWN\n")
            self.assertTrue(validate_report_file(report, sections)["ok"])
            report.write_text("## Verdetto\nok\n")
            self.assertEqual(
                validate_report_file(report, sections)["missing"], ["Metriche"])
        plan = make_plan(
            self.policy, phase="fase140", prompt=self.long,
            task_class="explore", data_class="internal",
            prompt_source="file", max_turns_override=6,
            max_total_tool_calls=8)
        reasons = enforcement_reasons(
            plan,
            {"cache_miss": 35000, "output_tokens": 12001},
            {"turns_observed": 7, "tool_calls_observed": 9})
        self.assertEqual(
            set(reasons),
            {"cache_miss_cap", "output_tokens_cap", "max_turns",
             "max_total_tool_calls"})


if __name__ == "__main__":
    unittest.main()
