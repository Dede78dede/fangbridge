"""Mock-based tests for the public Claw D-Bus and SSH handlers."""
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-servers"))


def _assert_envelope(response: dict, expected_id: int = 1) -> dict:
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == expected_id
    assert ("result" in response) != ("error" in response)
    return response


def _result_payload(response: dict) -> dict:
    response = _assert_envelope(response)
    assert "result" in response
    assert response["result"].get("isError") is not True
    content = response["result"].get("content")
    assert isinstance(content, list) and len(content) == 1
    assert content[0].get("type") == "text"
    payload = json.loads(content[0]["text"])
    assert isinstance(payload, dict)
    return payload


def test_result_payload_rejects_mcp_tool_error_envelope():
    response = {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "isError": True,
            "content": [{"type": "text", "text": "{\"error\":\"synthetic failure\"}"}],
        },
    }
    with pytest.raises(AssertionError):
        _result_payload(response)


def _stub_subprocess(monkeypatch, module, stdout: str):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(stdout=stdout, stderr="", returncode=0)

    monkeypatch.setattr(
        module,
        "subprocess",
        SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired),
    )
    return calls


class TestClawDBus:
    def test_dbus_import_and_tools_list(self):
        import claw_dbus

        response = _assert_envelope(
            claw_dbus.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
        )
        names = [tool["name"] for tool in response["result"]["tools"]]
        assert names == ["dbus_listen", "dbus_send", "dbus_services"]

    def test_dbus_services_uses_stubbed_session_bus(self, monkeypatch):
        import claw_dbus

        calls = _stub_subprocess(monkeypatch, claw_dbus, "org.freedesktop.DBus\n:1.5")
        response = claw_dbus.handle(
            {
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "dbus_services", "arguments": {}},
            }
        )
        payload = _result_payload(response)
        assert payload == {"services": "org.freedesktop.DBus\n:1.5"}
        assert calls == [
            (
                [
                    "dbus-send", "--session", "--dest=org.freedesktop.DBus",
                    "--type=method_call", "--print-reply", "/org/freedesktop/DBus",
                    "org.freedesktop.DBus.ListNames",
                ],
                {"capture_output": True, "text": True, "timeout": 5},
            )
        ]

    def test_dbus_listen_uses_stubbed_monitor(self, monkeypatch):
        import claw_dbus

        calls = _stub_subprocess(monkeypatch, claw_dbus, "signal-one\nsignal-two\n")
        payload = _result_payload(
            claw_dbus.handle(
                {
                    "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                    "params": {
                        "name": "dbus_listen",
                        "arguments": {"interface": "org.example.Bus", "duration_s": 1},
                    },
                }
            )
        )
        assert payload == {
            "interface": "org.example.Bus", "duration_s": 1,
            "events": 2, "sample": ["signal-one", "signal-two"],
        }
        assert calls == [
            (
                [
                    "timeout", "1", "dbus-monitor", "--session",
                    "interface='org.example.Bus'",
                ],
                {"capture_output": True, "text": True, "timeout": 6},
            )
        ]


class TestClawSSH:
    def test_ssh_import_and_tools_list(self):
        import claw_ssh

        response = _assert_envelope(
            claw_ssh.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
        )
        names = [tool["name"] for tool in response["result"]["tools"]]
        assert names == ["ssh_exec", "ssh_upload", "ssh_download", "ssh_health"]

    def test_ssh_health_uses_stubbed_transport(self, monkeypatch):
        import claw_ssh

        calls = _stub_subprocess(monkeypatch, claw_ssh, "OK\n")
        payload = _result_payload(
            claw_ssh.handle(
                {
                    "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                    "params": {"name": "ssh_health", "arguments": {"host": "localhost"}},
                }
            )
        )
        assert payload == {
            "host": "localhost", "command": "echo OK", "exit_code": 0,
            "stdout": "OK\n", "stderr": "",
        }
        assert calls == [
            (
                [
                    "ssh", "-o", "StrictHostKeyChecking=accept-new",
                    "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                    "localhost", "echo OK",
                ],
                {"capture_output": True, "text": True, "timeout": 30},
            )
        ]
