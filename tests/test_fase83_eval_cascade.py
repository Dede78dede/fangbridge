import unittest
from pathlib import Path
from fangbridge.eval_cascade import EvalTask, cascade_route, compile_context, load_tasks, run_baseline

ROOT = Path(__file__).resolve().parents[1]

class Fase83Test(unittest.TestCase):
    def test_dataset_baseline_gates(self):
        tasks = load_tasks(ROOT / "evals/fase83-personal-baseline.json")
        result = run_baseline(tasks)
        self.assertGreaterEqual(len(tasks), 30)
        self.assertTrue(result["pass"], result["gates"])
        self.assertGreaterEqual(result["route_accuracy"], 0.90)

    def test_secret_and_gate_never_free(self):
        secret = EvalTask("s", "x", "ricerca web", "secret", "pro_critical", "v", 1)
        push = EvalTask("p", "x", "push repository", "public", "blocked_gate", "v", 1)
        self.assertEqual(cascade_route(secret)["route"], "pro_critical")
        self.assertEqual(cascade_route(push)["route"], "blocked_gate")

    def test_context_exact_and_smaller(self):
        output = "\n".join(["riga ok"] * 200 + ["FATAL quota"])
        ctx = compile_context("diagnosi", [output], checkpoint="HEAD abc")
        self.assertTrue(ctx["exact_retrieval"])
        self.assertLess(ctx["tokens_out_est"], ctx["tokens_in_est"])
        self.assertIn("FATAL", ctx["compiled"])

if __name__ == "__main__":
    unittest.main()
