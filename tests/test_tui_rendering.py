"""TUI and CLI output tests with a hermetic MCP subprocess smoke."""
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
CLI_SERVER = ROOT / "mcp-servers" / "fangbridge_cli_orchestrator.py"
_SITE_CUSTOMIZE = '''
import subprocess

def _run(argv, *args, **kwargs):
    if isinstance(argv, (list, tuple)) and len(argv) == 2 and argv[0] == "which":
        return subprocess.CompletedProcess(argv, 1, "", "")
    raise RuntimeError("unexpected subprocess call blocked by offline test")

def _blocked_popen(*args, **kwargs):
    raise RuntimeError("child process launch is disabled in this test")

subprocess.run = _run
subprocess.Popen = _blocked_popen
'''


def _rpc_response(stdout: str) -> dict:
    lines = [line for line in stdout.splitlines() if line.strip()]
    assert len(lines) == 1, f"Expected one JSON-RPC response, got {len(lines)}: {lines!r}"
    response = json.loads(lines[0])
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == 1
    assert ("result" in response) != ("error" in response)
    return response


def _call_cli_detect(tmp_path: Path) -> dict:
    bootstrap = tmp_path / "bootstrap"
    bootstrap.mkdir(parents=True, exist_ok=True)
    (bootstrap / "sitecustomize.py").write_text(_SITE_CUSTOMIZE, encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    env = {
        "PATH": os.defpath,
        "HOME": str(home),
        "PYTHONPATH": os.pathsep.join(
            (str(bootstrap), str(ROOT / "src"), str(ROOT / "mcp-servers"))
        ),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
    }
    request = {
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "cli_detect", "arguments": {}},
    }
    process = subprocess.run(
        [sys.executable, str(CLI_SERVER)],
        input=json.dumps(request) + "\n",
        capture_output=True,
        text=True,
        timeout=10,
        cwd=ROOT,
        env=env,
    )
    response = _rpc_response(process.stdout)
    assert process.returncode == 0, process.stderr[-1000:]
    assert "result" in response
    result = response["result"]
    assert isinstance(result, dict)
    assert result.get("isError") is not True
    content = result.get("content")
    assert isinstance(content, list) and len(content) == 1
    payload = json.loads(content[0]["text"])
    assert isinstance(payload, dict)
    return payload


class TestTUIOutput:
    def test_status_contains_version(self):
        from fangbridge.cli.tui import TUIBridge

        result = asyncio.run(TUIBridge().status())
        assert result.get("version", "").startswith("8.")

    def test_module_status_count(self):
        from fangbridge.cli.tui import TUIBridge

        modules = asyncio.run(TUIBridge().list_modules())
        assert len(modules) >= 15, f"Only {len(modules)} modules"

    def test_health_all_keys(self):
        from fangbridge.cli.tui import TUIBridge

        health = asyncio.run(TUIBridge().health())
        assert "status" in health
        assert "ram_free_mb" in health
        assert isinstance(health.get("ram_free_mb"), (int, float))

    def test_quick_health_all_checks(self):
        from fangbridge.cli.tui import get_tui

        health = asyncio.run(get_tui().quick_health())
        checks = health.get("checks", {})
        assert {"ram_ok", "db_ok", "modules_ok"} <= set(checks)


class TestCLI:
    def test_cli_detect_returns_typed_tool_map(self, tmp_path):
        payload = _call_cli_detect(tmp_path)
        assert set(payload) == {"claude", "codex", "aider", "gemini_cli", "cursor"}
        assert all(value is False for value in payload.values())
