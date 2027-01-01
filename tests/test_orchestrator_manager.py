"""Hermetic read-only tests for the public orchestrator MCP manager."""
import json
import importlib.util
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MCP_PATH = ROOT / "mcp-servers" / "fangbridge_orchestrator_manager.py"
_SITE_CUSTOMIZE = '''
import subprocess

def _blocked(*args, **kwargs):
    raise RuntimeError("child process launch is disabled in this test")

subprocess.Popen = _blocked
'''


def _server_env(home: Path) -> dict[str, str]:
    private_home = home / ".deepseek"
    (private_home / "data").mkdir(parents=True, exist_ok=True)
    (private_home / "logs").mkdir(parents=True, exist_ok=True)
    config = private_home / "mcp.json"
    if not config.exists():
        config.write_text('{"servers": {}}', encoding="utf-8")
    bootstrap = home / "bootstrap"
    bootstrap.mkdir(parents=True, exist_ok=True)
    (bootstrap / "sitecustomize.py").write_text(_SITE_CUSTOMIZE, encoding="utf-8")
    return {
        "PATH": os.defpath,
        "HOME": str(home),
        "PYTHONPATH": os.pathsep.join(
            (str(bootstrap), str(ROOT / "src"), str(ROOT / "mcp-servers"))
        ),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
    }


def _call_orch(method: str, home: Path, name: str = "", args: dict | None = None) -> subprocess.CompletedProcess[str]:
    request = {
        "jsonrpc": "2.0", "id": 1, "method": method,
        "params": {"name": name, "arguments": args or {}},
    }
    return subprocess.run(
        [sys.executable, str(MCP_PATH)],
        input=json.dumps(request) + "\n",
        capture_output=True,
        text=True,
        timeout=10,
        cwd=ROOT,
        env=_server_env(home),
    )


def _rpc_response(process: subprocess.CompletedProcess[str]) -> dict:
    assert process.returncode == 0, process.stderr[-1000:]
    lines = [line for line in process.stdout.splitlines() if line.strip()]
    assert len(lines) == 1, f"Expected one JSON-RPC response, got {len(lines)}: {lines!r}"
    response = json.loads(lines[0])
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == 1
    assert ("result" in response) != ("error" in response)
    return response


def _tool_payload(response: dict) -> dict:
    assert "result" in response
    result = response["result"]
    assert isinstance(result, dict)
    assert result.get("isError") is not True
    content = result.get("content")
    assert isinstance(content, list) and len(content) == 1
    assert content[0].get("type") == "text"
    payload = json.loads(content[0]["text"])
    assert isinstance(payload, dict)
    return payload


class TestOrchestratorTools:
    def test_tools_list(self, tmp_path):
        response = _rpc_response(_call_orch("tools/list", tmp_path / "home"))
        tools = response["result"].get("tools")
        assert isinstance(tools, list)
        assert {tool["name"] for tool in tools} == {
            "orch_warm", "orch_stop", "orch_pool", "orch_affinity",
            "orch_smart_warm", "orch_health",
        }

    def test_orch_health(self, tmp_path):
        payload = _tool_payload(
            _rpc_response(_call_orch("tools/call", tmp_path / "home", "orch_health"))
        )
        assert isinstance(payload.get("pool_size"), int) and payload["pool_size"] == 0
        assert isinstance(payload.get("ram_mb"), int) and payload["ram_mb"] >= 0
        assert payload.get("pool") == {}

    def test_orch_pool(self, tmp_path):
        payload = _tool_payload(
            _rpc_response(_call_orch("tools/call", tmp_path / "home", "orch_pool"))
        )
        assert set(payload) == {"pool", "ram"}
        assert payload["pool"] == {}
        assert isinstance(payload["ram"], int) and payload["ram"] >= 0

    def test_orch_affinity_without_local_registry(self, tmp_path):
        payload = _tool_payload(
            _rpc_response(
                _call_orch("tools/call", tmp_path / "home", "orch_affinity", {"task": "code"})
            )
        )
        assert payload == {"task": "code", "best_servers": []}

    def test_orch_smart_warm_without_local_registry(self, tmp_path):
        payload = _tool_payload(
            _rpc_response(
                _call_orch("tools/call", tmp_path / "home", "orch_smart_warm", {"task": "code"})
            )
        )
        assert payload == {"task": "code", "warmed": []}

    def test_orch_stop_unknown_name_is_idempotent(self, tmp_path):
        payload = _tool_payload(
            _rpc_response(
                _call_orch("tools/call", tmp_path / "home", "orch_stop", {"name": "synthetic-missing"})
            )
        )
        assert payload == {"ok": True}

    def test_orch_warm_rejects_unconfigured_name(self, tmp_path):
        home = tmp_path / "home"
        private_home = home / ".deepseek"
        private_home.mkdir(parents=True, exist_ok=True)
        (private_home / "mcp.json").write_text('{"servers": {}}', encoding="utf-8")
        payload = _tool_payload(
            _rpc_response(
                _call_orch("tools/call", home, "orch_warm", {"name": "synthetic-missing"})
            )
        )
        assert payload == {"ok": False}

    def test_warm_configured_server_uses_synthetic_process(self, tmp_path, monkeypatch):
        home = tmp_path / "home"
        private_home = home / ".deepseek"
        (private_home / "data").mkdir(parents=True)
        (private_home / "logs").mkdir(parents=True)
        (private_home / "mcp.json").write_text(
            json.dumps(
                {"servers": {"synthetic-server": {
                    "command": "synthetic-server", "args": ["--offline"]
                }}}
            ),
            encoding="utf-8",
        )
        monkeypatch.setenv("HOME", str(home))
        monkeypatch.syspath_prepend(str(MCP_PATH.parent))
        spec = importlib.util.spec_from_file_location(
            "fangbridge_orchestrator_manager_test", MCP_PATH
        )
        assert spec is not None and spec.loader is not None
        manager = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(manager)
        monkeypatch.setattr(manager, "free_ram", lambda: 4096)
        monkeypatch.setattr(manager, "rate_check", lambda _client_ip: True)
        monkeypatch.setattr(manager.time, "sleep", lambda _delay: None)

        class FakeStdin:
            def __init__(self):
                self.data = b""

            def write(self, data):
                self.data += data
                return len(data)

            def flush(self):
                return None

        class FakeStdout:
            def readline(self):
                return b'{"jsonrpc":"2.0","id":1,"result":{"tools":[]}}\n'

        class FakeProcess:
            def __init__(self):
                self.stdin = FakeStdin()
                self.stdout = FakeStdout()
                self.returncode = None

            def poll(self):
                return self.returncode

            def kill(self):
                self.returncode = -9

            def wait(self, timeout=None):
                self.returncode = 0
                return 0

            def terminate(self):
                self.returncode = -15

        launched = []

        def fake_popen(command, **kwargs):
            process = FakeProcess()
            launched.append((command, kwargs, process))
            return process

        monkeypatch.setattr(manager.subprocess, "Popen", fake_popen)
        import select

        monkeypatch.setattr(
            select, "select", lambda readers, _writers, _errors, _timeout=None: (readers, [], [])
        )
        try:
            manager.ensure_registry()
            response = manager.handle(
                {
                    "jsonrpc": "2.0",
                    "id": 17,
                    "method": "tools/call",
                    "params": {
                        "name": "orch_warm",
                        "arguments": {"name": "synthetic-server"},
                    },
                }
            )
            assert response == {
                "jsonrpc": "2.0",
                "id": 17,
                "result": {"content": [{"type": "text", "text": json.dumps({"ok": True})}]},
            }
            assert len(launched) == 1
            command, kwargs, process = launched[0]
            assert command == ["synthetic-server", "--offline"]
            assert kwargs == {
                "stdin": manager.subprocess.PIPE,
                "stdout": manager.subprocess.PIPE,
                "stderr": manager.subprocess.DEVNULL,
            }
            assert json.loads(process.stdin.data) == {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/list",
                "params": {},
            }
            row = manager.conn.execute(
                "SELECT status FROM registry WHERE name=?", ("synthetic-server",)
            ).fetchone()
            assert row == ("warm",)
        finally:
            if "synthetic-server" in manager._pool:
                manager.stop("synthetic-server")
            manager.conn.close()

    def test_unknown_tool_returns_protocol_error(self, tmp_path):
        response = _rpc_response(
            _call_orch("tools/call", tmp_path / "home", "not_a_tool", {})
        )
        assert response["error"] == {"code": -32601, "message": "Not found"}


class TestOrchestratorStorage:
    def test_registry_tables_are_created_under_temporary_home(self, tmp_path):
        home = tmp_path / "home"
        _rpc_response(_call_orch("tools/list", home))
        database = home / ".deepseek" / "data" / "orchestrator.db"
        assert database.is_file()
        with sqlite3.connect(database) as connection:
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
        assert {"registry", "usage_log"} <= tables

    def test_tools_list_returns_quickly(self, tmp_path):
        start = time.monotonic()
        response = _rpc_response(_call_orch("tools/list", tmp_path / "home"))
        assert response["result"]["tools"]
        assert time.monotonic() - start < 5
