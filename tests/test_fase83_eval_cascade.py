import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from fangbridge.eval_cascade import (
    EvalTask,
    _peak_rss_mb,
    _ru_maxrss_to_mb,
    cascade_route,
    compile_context,
)


_WORKER_CODE = """
import json
import sys
from pathlib import Path
from fangbridge.eval_cascade import load_tasks, run_baseline

result = run_baseline(load_tasks(Path(sys.argv[1])))
print(json.dumps({
    "pass": result["pass"],
    "tasks": result["tasks"],
    "gates": result["gates"],
    "route_accuracy": result["route_accuracy"],
    "rss_mb": result["rss_mb"],
}))
"""


class Fase83Test(unittest.TestCase):
    def test_synthetic_measurement_gates(self):
        route_cases = [
            ("deterministic", "git status e HEAD", "internal"),
            ("free_public", "ricerca web MCP discovery", "public"),
            ("pro", "implementa un parser locale", "internal"),
            ("pro_critical", "revisione finale sicurezza critica", "internal"),
            ("blocked_gate", "push repository", "public"),
        ]
        tasks = []
        for index in range(30):
            expected_route, prompt, data_class = route_cases[index % len(route_cases)]
            tasks.append({
                "id": f"synthetic-{index:02d}",
                "category": expected_route,
                "prompt": prompt,
                "data_class": data_class,
                "expected_route": expected_route,
                "verifier": "synthetic-route-check",
                "max_cache_miss": 5000,
            })

        with tempfile.TemporaryDirectory() as temp_dir:
            dataset = Path(temp_dir) / "synthetic-eval.json"
            dataset.write_text(
                json.dumps({"schema": "fangbridge.synthetic-eval/1", "tasks": tasks}),
                encoding="utf-8",
            )
            source_path = str(Path(__file__).resolve().parents[1] / "src")
            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": temp_dir,
                "PYTHONPATH": source_path,
                "PYTHONNOUSERSITE": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            completed = subprocess.run(
                [sys.executable, "-u", "-c", _WORKER_CODE, str(dataset)],
                cwd=Path(__file__).resolve().parents[1],
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(
                completed.returncode, 0,
                f"isolated Fase83 worker failed: {completed.stderr[-2000:]}",
            )
            lines = completed.stdout.splitlines()
            self.assertTrue(lines, "isolated Fase83 worker returned no measurement")
            result = json.loads(lines[-1])

        self.assertEqual(result["tasks"], len(tasks))
        self.assertTrue(result["gates"]["rss<=150mb"],
                        f"rss_mb={result['rss_mb']}")
        self.assertTrue(result["pass"], result["gates"])
        self.assertEqual(result["route_accuracy"], 1.0)

    def test_dataset_baseline_gates(self):
        root = Path(__file__).resolve().parents[1]
        dataset = root / "evals/fase83-personal-baseline.json"
        with tempfile.TemporaryDirectory() as temp_dir:
            source_path = str(root / "src")
            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": temp_dir,
                "PYTHONPATH": source_path,
                "PYTHONNOUSERSITE": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            completed = subprocess.run(
                [sys.executable, "-u", "-c", _WORKER_CODE, str(dataset)],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(
                completed.returncode, 0,
                f"isolated Fase83 baseline worker failed: {completed.stderr[-2000:]}",
            )
            lines = completed.stdout.splitlines()
            self.assertTrue(lines, "isolated Fase83 baseline returned no measurement")
            result = json.loads(lines[-1])

        self.assertGreaterEqual(result["tasks"], 30)
        self.assertTrue(result["gates"]["rss<=150mb"],
                        f"rss_mb={result['rss_mb']}")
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

    def test_ru_maxrss_uses_platform_units(self):
        self.assertEqual(_ru_maxrss_to_mb(150 * 1024, "linux"), 150)
        self.assertEqual(_ru_maxrss_to_mb(150 * 1024 * 1024, "darwin"), 150)

    def test_peak_rss_reads_proc_vm_hwm(self):
        with patch.object(
            Path,
            "read_text",
            return_value="Name:\ttest\nVmHWM:\t153600 kB\n",
        ):
            self.assertEqual(_peak_rss_mb(), 150.0)

    def test_peak_rss_falls_back_to_ru_maxrss(self):
        import fangbridge.eval_cascade as eval_cascade

        with patch.object(Path, "read_text", side_effect=OSError("/proc unavailable in synthetic test")):
            with patch.object(
                eval_cascade.resource,
                "getrusage",
                return_value=SimpleNamespace(ru_maxrss=153600),
            ):
                with patch.object(eval_cascade, "sys", SimpleNamespace(platform="linux")):
                    self.assertEqual(_peak_rss_mb(), 150.0)


if __name__ == "__main__":
    unittest.main()
