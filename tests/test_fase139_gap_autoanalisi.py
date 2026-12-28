import importlib.util, json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.budget_policy import UsageAccumulator, build_command, load_policy, make_plan
from fangbridge.discoverability import data_allowed, web_egress
from fangbridge.lazy_executor import admission, execute, shortlist, status
from fangbridge.lazy_integration import capability_card, partition, reconciliation, self_model


class Fase139(unittest.TestCase):
    def test_partition_exact_skill_b_serena_d_safedep_a(self):
        p = partition(ROOT)
        self.assertTrue(p["sum_ok"])
        self.assertEqual(sum(p["counts"].values()), p["catalog_entries"])
        by = {r["id"]: r for r in p["rows"]}
        self.assertEqual(by["skill-registry"]["autonomy_class"], "B")
        self.assertEqual(by["serena-readonly"]["autonomy_class"], "D")
        self.assertEqual(by["safedep-vet"]["autonomy_class"], "A")
        self.assertTrue(admission("safedep-vet", data_class="public", root=ROOT)["allowlisted"])
        self.assertEqual(admission("safedep-vet", data_class="internal", root=ROOT)["decision"], "deny")

    def test_capability_card_complete_reconciliation(self):
        p = partition(ROOT)
        for row in p["rows"]:
            for field in ("trust", "privileges", "ram_p95_mb", "ram_source",
                          "last_test", "data_class_direction", "web_egress",
                          "component_owner"):
                self.assertIn(field, row)
        serena = [r for r in p["rows"] if r["id"] == "serena-readonly"][0]
        self.assertEqual(serena["ram_p95_mb"], 278)
        r = reconciliation(ROOT)
        self.assertEqual(r["unmapped"], [])
        self.assertEqual(r["catalog_entries"], p["catalog_entries"])
        m = self_model(ROOT)
        self.assertTrue(m["autonomy_partition"]["sum_ok"])
        self.assertEqual(m["catalog_component_reconciliation"]["unmapped"], [])

    def test_secret_never_web_even_pay(self):
        entry = {"id": "synthetic-web-pay", "state": "opt_in", "kind": "tool",
                 "data_classes": ["public", "internal", "secret"],
                 "cost": "pay", "tags": ["web", "search"], "ram_mb": 10,
                 "schema_tokens": 0, "doc": "docs/139-gap-autoanalisi-lazy-executor.md"}
        self.assertTrue(web_egress(entry))
        self.assertFalse(data_allowed(entry, "secret"))
        self.assertTrue(data_allowed(entry, "internal"))
        local = {**entry, "id": "synthetic-local", "kind": "cli",
                 "cost": "local", "tags": ["locale"]}
        self.assertFalse(web_egress(local))
        self.assertTrue(data_allowed(local, "secret"))

    def test_shortlist_arxiv_admitted_first(self):
        s = shortlist("paper arxiv ricerca", data_class="public", root=ROOT)
        self.assertTrue(s["admitted"], s)
        self.assertEqual(s["admitted"][0]["id"], "arxiv-subset")
        self.assertLessEqual(len(s["hook_text"]), 700)

    def test_state_dir_degraded_status_and_execute_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            blocked = Path(td) / "file"
            blocked.write_text("x")
            ledger = blocked / "ledger.sqlite3"
            st = status(ledger, root=ROOT)
            self.assertTrue(st["degraded"])
            self.assertFalse(st["ledger_accessible"])
            self.assertIn("--add-dir", st["remediation"])
            out = execute("cohesion-check", data_class="internal", root=ROOT,
                          ledger_path=ledger, use_scope=False)
            self.assertEqual(out["decision"], "deny")
            self.assertFalse(out["executed"])

    def test_budget_metrics_and_approved_state_dir_command(self):
        acc = UsageAccumulator()
        acc.add({"type": "turn_usage", "turn": 1, "input_tokens": 100,
                 "prompt_cache_hit_tokens": 40, "output_tokens": 5})
        acc.add({"type": "tool_call", "name": "exec_shell"})
        self.assertEqual(acc.metrics()["turns_observed"], 1)
        self.assertEqual(acc.metrics()["tool_calls_observed"], 1)
        policy = load_policy(ROOT / "config" / "budget-policy.toml")
        plan = make_plan(policy, phase="fase139", prompt="x",
                         task_class="explore", data_class="internal")
        cmd = build_command(plan, "x", permission_mode="plan")
        self.assertIn("--add-dir", cmd)
        self.assertTrue(any(c.endswith(".local/state/fangbridge/lazy-executor") for c in cmd))
        self.assertIn("workspace-write", cmd)

    def test_hook_protected_policy_paths(self):
        spec = importlib.util.spec_from_file_location(
            "gate139", ROOT / "hooks" / "tool_call_before_gate.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(
            mod._protected_policy_hit('{"path":"src/fangbridge/lazy_executor.py"}'),
            "src/fangbridge/lazy_executor.py")
        self.assertIsNone(mod._protected_policy_hit('{"path":"README.md"}'))


if __name__ == "__main__":
    unittest.main()
