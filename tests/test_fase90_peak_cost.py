"""Fase90 cost and launcher guard regression tests (offline only)."""
from contextlib import redirect_stderr, redirect_stdout
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "hooks"))

from fangbridge.budget_policy import cost_time_gate, load_policy, peak_cost_status
import budget_hook


def _isolated_env(home: Path, *, pythonpath: Path | None = None) -> dict[str, str]:
    env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL") if key in os.environ}
    env.update({"HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1"})
    if pythonpath is not None:
        env["PYTHONPATH"] = str(pythonpath)
    return env


def _write_mcp_fixture(root: Path, core_lite_servers: list[str]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    fixture = {
        "servers": {name: {"command": "synthetic"} for name in core_lite_servers}
    }
    (root / "mcp.json").write_text(
        json.dumps(fixture, sort_keys=True), encoding="utf-8"
    )


def _prepare_budget_sandbox(root: Path, core_lite_servers: list[str]) -> Path:
    (root / "scripts").mkdir(parents=True)
    (root / "config").mkdir()
    (root / "src").mkdir()
    shutil.copy2(
        ROOT / "scripts" / "fang-codewhale-budget",
        root / "scripts" / "fang-codewhale-budget",
    )
    shutil.copy2(
        ROOT / "config" / "budget-policy.toml",
        root / "config" / "budget-policy.toml",
    )
    shutil.copytree(ROOT / "src" / "fangbridge", root / "src" / "fangbridge")
    _write_mcp_fixture(root, core_lite_servers)
    return root / "scripts" / "fang-codewhale-budget"


def _load_budget_cli():
    path = ROOT / "scripts" / "fang-codewhale-budget"
    loader = importlib.machinery.SourceFileLoader("fang_codewhale_budget_test", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class PeakCostTest(unittest.TestCase):
    def setUp(self):
        self.policy = load_policy(ROOT / "config/budget-policy.toml")
        # Synthetic historical ban: test the guard without relying on live policy state.
        self.policy["codewhale_ban"] = {
            "enabled": True,
            "until": "2026-12-26T00:00:00+01:00",
            "reason": "fixture",
        }

    def test_peak_rome_winter_weekend_holiday(self):
        status = peak_cost_status(
            self.policy,
            provider="deepseek",
            model="deepseek-v4-pro",
            now="2026-12-25T03:35:00+01:00",
        )
        self.assertTrue(status["is_peak"] and status["applies"])
        self.assertEqual(status["local_windows_today"], ["02:00-05:00", "07:00-11:00"])
        status = peak_cost_status(
            self.policy,
            provider="deepseek",
            model="deepseek-v4-pro",
            now="2026-12-26T03:35:00+01:00",
        )
        self.assertFalse(status["is_peak"])
        policy = dict(self.policy)
        policy["peak_pricing"] = dict(
            self.policy["peak_pricing"],
            chinese_public_holidays=["2026-12-25"],
        )
        self.assertFalse(
            peak_cost_status(
                policy,
                provider="deepseek",
                model="x",
                now="2026-12-25T03:35:00+01:00",
            )["is_peak"]
        )

    def test_dst_and_free_openrouter(self):
        status = peak_cost_status(
            self.policy,
            provider="deepseek",
            model="deepseek-v4-pro",
            now="2026-07-01T03:30:00+02:00",
        )
        self.assertTrue(status["is_peak"])
        self.assertEqual(status["local_windows_today"][0], "03:00-06:00")
        status = peak_cost_status(
            self.policy,
            provider="openrouter",
            model="openrouter/free",
            now="2026-12-25T03:35:00+01:00",
        )
        self.assertTrue(status["is_peak"])
        self.assertFalse(status["applies"])

    def test_gate_ban_peak_overrides(self):
        gate = cost_time_gate(
            self.policy,
            provider="deepseek",
            model="deepseek-v4-pro",
            now="2026-12-25T03:35:00+01:00",
        )
        self.assertTrue(gate["blocked"] and gate["codewhale_ban"]["active"])
        gate = cost_time_gate(
            self.policy,
            provider="deepseek",
            model="deepseek-v4-pro",
            now="2026-12-25T03:35:00+01:00",
            allow_peak=True,
            revoke_ban=True,
        )
        self.assertTrue(gate["allowed"])
        gate = cost_time_gate(
            self.policy,
            provider="openrouter",
            model="openrouter/free",
            now="2026-12-26T03:35:00+01:00",
        )
        self.assertTrue(gate["allowed"] and not gate["codewhale_ban"]["active"])

    def test_wrapper_plan_blocks_without_codewhale(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            sandbox_root = Path(temp_dir) / "checkout"
            home = Path(temp_dir) / "home"
            home.mkdir()
            wrapper = _prepare_budget_sandbox(
                sandbox_root, self.policy["core_lite_servers"]
            )
            result = subprocess.run(
                [
                    str(wrapper),
                    "plan",
                    "--phase",
                    "fase90-test",
                    "--prompt",
                    "synthetic fixture",
                    "--at",
                    "2026-12-25T03:35:00+01:00",
                ],
                text=True,
                capture_output=True,
                timeout=20,
                env=_isolated_env(home, pythonpath=sandbox_root / "src"),
            )
        self.assertEqual(result.returncode, 3)
        self.assertIn("COSTO ELEVATO", result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["core_lite_ok"])
        self.assertTrue(payload["cost_time"]["blocked"])

    def test_wrapper_run_guard_blocks_before_spawning_codewhale(self):
        cli = _load_budget_cli()
        with tempfile.TemporaryDirectory() as temp_dir:
            sandbox_root = Path(temp_dir)
            core_lite_servers = ["synthetic-core"]
            _write_mcp_fixture(sandbox_root, core_lite_servers)
            self.assertEqual(
                cli.core_lite_enabled(sandbox_root / "mcp.json"), core_lite_servers
            )

            class FakeLedger:
                def __init__(self, path):
                    self.path = path

                def phase_totals(self, phase):
                    return {"cache_miss": 0}

                def close(self):
                    pass

            denied = {"allowed": False, "blocked": True, "reasons": ["synthetic guard"]}
            stdout = io.StringIO()
            stderr = io.StringIO()
            policy = {
                "ledger_path": "unused",
                "core_lite_servers": core_lite_servers,
            }
            with (
                mock.patch.object(cli, "ROOT", sandbox_root),
                mock.patch.object(cli, "load_policy", return_value=policy),
                mock.patch.object(cli, "BudgetLedger", FakeLedger),
                mock.patch.object(
                    cli,
                    "make_plan",
                    return_value=SimpleNamespace(provider="deepseek", model="deepseek-v4-pro"),
                ),
                mock.patch.object(cli, "cost_time_gate", return_value=denied),
                mock.patch.object(
                    cli.subprocess,
                    "Popen",
                    side_effect=AssertionError("CodeWhale must not start when the guard denies"),
                ),
                mock.patch.object(
                    sys,
                    "argv",
                    [str(sandbox_root / "scripts/fang-codewhale-budget"), "run", "--phase", "fase90-test", "--prompt", "synthetic"],
                ),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                result = cli.main()

        self.assertEqual(result, 5)
        self.assertIn("blocked_cost_time", stdout.getvalue())
        self.assertIn("synthetic guard", stderr.getvalue())

    def test_launcher_dry_run_never_executes_codewhale(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            home = root / "home"
            bin_dir = root / "bin"
            home.mkdir()
            bin_dir.mkdir()
            marker = root / "codewhale-was-executed"
            fake = bin_dir / "codewhale"
            fake.write_text(
                "#!/bin/sh\nprintf called > \"$CALL_MARKER\"\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            env = _isolated_env(home)
            env.update(
                {
                    "PATH": str(bin_dir) + os.pathsep + env.get("PATH", ""),
                    "FANGBRIDGE_WORKSPACE": str(ROOT),
                    "CALL_MARKER": str(marker),
                }
            )
            result = subprocess.run(
                [str(ROOT / "scripts/fangbridge-launcher"), "--dry-run", "--profile", "osservazione"],
                text=True,
                capture_output=True,
                timeout=20,
                env=env,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("DRY-RUN", result.stdout)
        self.assertFalse(marker.exists())

    def test_hook_warning(self):
        output = budget_hook.handle(
            {"session_id": "fase90", "text": "synthetic"},
            now="2026-12-25T03:35:00+01:00",
        )
        self.assertIn("COSTO ELEVATO", output["text"])


if __name__ == "__main__":
    unittest.main()
