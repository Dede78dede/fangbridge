"""Focused shell-safety regressions for the S3 legacy batch."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "mcp-servers"))

import fangbridge_edge_mode as edge_mode
import fangbridge_predictive as predictive


class TestShellSafetyS3(unittest.TestCase):
    def mock_run(self, stdout):
        calls = []

        def fake_run(args, **kwargs):
            calls.append((args, kwargs))
            return SimpleNamespace(stdout=stdout, stderr="", returncode=0)

        patcher = mock.patch.object(edge_mode.subprocess, "run", fake_run)
        patcher.start()
        self.addCleanup(patcher.stop)
        return calls

    def test_edge_free_ram_uses_argv_and_parses_available_memory(self):
        calls = self.mock_run(
            "              total        used        free      shared  buff/cache   available\n"
            "Mem:           4096        1024        1024          10        2048        2048\n"
        )

        self.assertEqual(edge_mode.free_ram_mb(), 2048)
        self.assertEqual(
            calls,
            [
                (
                    ["free", "-m"],
                    {"shell": False, "capture_output": True, "text": True, "timeout": 3},
                )
            ],
        )

    def test_edge_apply_rejects_shell_metacharacters_without_process(self):
        calls = self.mock_run("")
        payload = "standard; touch /tmp/fangbridge-s3-marker #"

        response = edge_mode.handle(
            {
                "method": "tools/call",
                "id": 7,
                "params": {"name": "edge_apply", "arguments": {"profile": payload}},
            }
        )

        result = json.loads(response["result"]["content"][0]["text"])
        self.assertTrue(result["error"].startswith("Unknown profile:"))
        self.assertEqual(calls, [])

    def test_predictive_disk_uses_argv_and_parses_last_df_row(self):
        calls = self.mock_run(
            "Filesystem     1024-blocks  Used Available Capacity Mounted on\n"
            "/dev/root             1000   200       800      20% /\n"
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            with mock.patch.object(predictive, "HISTORY", str(Path(temp_dir) / "history.json")):
                result = predictive.check_disk()

        self.assertEqual(result["disk_pct"], 20)
        self.assertEqual(
            calls,
            [(["df", "/"], {"shell": False, "capture_output": True, "text": True})],
        )

    def test_predictive_ram_uses_argv_and_preserves_percentage(self):
        calls = self.mock_run(
            "              total        used        free      shared  buff/cache   available\n"
            "Mem:           1000         250         700           0          50         750\n"
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            with mock.patch.object(predictive, "HISTORY", str(Path(temp_dir) / "history.json")):
                result = predictive.check_ram()

        self.assertEqual(result["ram_pct"], 25)
        self.assertEqual(
            calls,
            [(["free"], {"shell": False, "capture_output": True, "text": True})],
        )

    def test_predictive_ram_guard_uses_argv_and_available_field(self):
        calls = self.mock_run(
            "              total        used        free      shared  buff/cache   available\n"
            "Mem:           1000         600         100           0         300         400\n"
        )

        self.assertIs(predictive._ram_ok(), True)
        self.assertEqual(
            calls,
            [
                (
                    ["free", "-m"],
                    {"shell": False, "capture_output": True, "text": True, "timeout": 3},
                )
            ],
        )

    def test_predictive_metacharacters_remain_json_stdin_not_shell_command(self):
        calls = self.mock_run("")
        payload = "; touch /tmp/fangbridge-s3-marker #"

        self.assertEqual(predictive.record_cause_effect(payload, "test"), {"stored": False})
        self.assertEqual(len(calls), 1)
        args, kwargs = calls[0]
        self.assertIsInstance(args, list)
        self.assertEqual(args[0], "python3")
        self.assertTrue(args[1].endswith("/fangbridge_memory.py"))
        self.assertIs(kwargs.get("shell", False), False)
        request = json.loads(kwargs["input"])
        self.assertIn(payload, request["params"]["arguments"]["content"])
        self.assertNotIn(payload, args)


if __name__ == "__main__":
    unittest.main()
