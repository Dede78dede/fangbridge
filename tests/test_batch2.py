"""Tests for repository-local FangBridge servers — batch 2."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "mcp-servers"
RUN_NETWORK_INTEGRATION = os.environ.get("FANGBRIDGE_RUN_NETWORK_INTEGRATION") == "1"

_OFFLINE_MODEL_SITE = r'''
import os
import socket
import subprocess
import urllib.request

def _blocked(*args, **kwargs):
    log = os.environ.get("FANGBRIDGE_OFFLINE_GUARD_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write("blocked external/process call\\n")
    raise RuntimeError("network access is blocked in the offline model test")

socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.gethostbyname = _blocked
socket.socket.connect = _blocked
socket.socket.connect_ex = _blocked
# urllib3 probes IPv6 by binding localhost during import; keep outbound
# connections blocked, load HTTP clients, then block listener operations.
try:
    import requests
    requests.sessions.Session.request = _blocked
except Exception:
    pass
try:
    import httpx
    httpx.Client.send = _blocked
    httpx.AsyncClient.send = _blocked
except Exception:
    pass
socket.socket.bind = _blocked
socket.socket.listen = _blocked
socket.socket.send = _blocked
socket.socket.sendall = _blocked
socket.socket.accept = _blocked
socket.socket.sendto = _blocked
urllib.request.urlopen = _blocked
urllib.request.urlretrieve = _blocked
os.system = _blocked
os.popen = _blocked
for _name in (
    "fork", "forkpty", "execv", "execve", "execl", "execlp", "execle",
    "execlpe", "execvp", "execvpe",
):
    if hasattr(os, _name):
        setattr(os, _name, _blocked)
subprocess.Popen = _blocked
subprocess.run = _blocked
subprocess.call = _blocked
subprocess.check_call = _blocked
subprocess.check_output = _blocked
try:
    import http.client
    http.client.HTTPConnection.connect = _blocked
except Exception:
    pass
'''


def _safe_env():
    env = {
        key: os.environ[key]
        for key in ("PATH", "HOME", "PYTHONDONTWRITEBYTECODE")
        if key in os.environ
    }
    paths = [str(ROOT / "src"), str(ROOT / "mcp-servers"), str(ROOT / "hooks")]
    env["PYTHONPATH"] = os.pathsep.join(paths)
    return env


def call_tool(server, tool, args=None, env=None, timeout=8):
    request = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool, "arguments": args or {}},
    })
    def run_with_env(child_env):
        completed = subprocess.run(
            [sys.executable, str(BASE / f"{server}.py")],
            input=request + "\n",
            capture_output=True,
            text=True,
            timeout=timeout,
            env=child_env,
            cwd=ROOT,
        )
        assert completed.returncode == 0, f"{server}/{tool} exited {completed.returncode}: {completed.stderr[:200]}"
        responses = []
        for line in completed.stdout.splitlines():
            try:
                response = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(response, dict) and response.get("id") == 1:
                responses.append(response)
        assert len(responses) == 1, f"{server}/{tool}: expected one response with id 1, got {len(responses)}"
        response = responses[0]
        assert response.get("jsonrpc") == "2.0"
        assert response.get("id") == 1
        assert ("result" in response) != ("error" in response)
        assert "error" not in response, f"{server}/{tool}: JSON-RPC error: {response['error']}"
        result = response["result"]
        assert isinstance(result, dict), f"{server}/{tool}: result is not an object"
        assert result.get("isError") is not True, f"{server}/{tool}: MCP tool reported isError"
        content = result.get("content", [])
        if content and isinstance(content[0], dict) and "text" in content[0]:
            try:
                return json.loads(content[0]["text"])
            except json.JSONDecodeError:
                return content[0]["text"]
        return result

    if env is not None:
        return run_with_env(env)
    with TemporaryDirectory(prefix="fangbridge-batch2-home-") as home:
        child_env = _safe_env()
        child_env["HOME"] = home
        return run_with_env(child_env)


def _assert_tool_success(result, tool):
    assert result is not None, f"{tool}: missing MCP result"
    assert not (isinstance(result, dict) and "error" in result), (
        f"{tool}: returned an error instead of a successful tool result: {result}"
    )


@pytest.mark.skipif(
    not RUN_NETWORK_INTEGRATION,
    reason=(
        "ssh_ls starts an SSH connection; Owner: Andrea; remedy: run only in a separately "
        "approved network-integration gate"
    ),
)
def test_ssh_remote():
    result = call_tool("fangbridge_ssh_remote", "ssh_ls", {"path": "."})
    _assert_tool_success(result, "ssh_ls")


def test_cli_orchestrator_detect_uses_synthetic_which(tmp_path):
    stub_dir = tmp_path / "bin"
    stub_dir.mkdir()
    which = stub_dir / "which"
    which.write_text(
        "#!/bin/sh\ncase \"$1\" in claude|gemini) exit 0 ;; *) exit 1 ;; esac\n",
        encoding="utf-8",
    )
    which.chmod(0o755)
    home = tmp_path / "home"
    home.mkdir()
    env = _safe_env()
    env["HOME"] = str(home)
    env["PATH"] = str(stub_dir) + os.pathsep + os.defpath
    result = call_tool("fangbridge_cli_orchestrator", "cli_detect", env=env)
    assert result == {
        "claude": True,
        "codex": False,
        "aider": False,
        "gemini_cli": True,
        "cursor": False,
    }


def test_mcp_generator_scaffold_compiles_and_handles_offline_requests():
    result = call_tool("fangbridge_mcp_generator", "mcp_scaffold", {"name": "test_server"})
    _assert_tool_success(result, "mcp_scaffold")
    code = result["code"]
    compiled = compile(code, "<synthetic-mcp-scaffold>", "exec")
    namespace = {
        "__name__": "synthetic_mcp_scaffold_test",
        "rate_check": lambda _client_ip: False,
    }
    exec(compiled, namespace)
    handle = namespace["handle"]

    rate_limited = handle({
        "jsonrpc": "2.0",
        "id": 41,
        "method": "tools/call",
        "params": {"name": "test_server_status", "arguments": {}},
    })
    assert rate_limited == {
        "jsonrpc": "2.0",
        "id": 41,
        "error": {"code": 429, "message": "Too Many Requests"},
    }

    namespace["rate_check"] = lambda _client_ip: True
    tools = handle({"jsonrpc": "2.0", "id": 42, "method": "tools/list", "params": {}})
    assert tools == {
        "jsonrpc": "2.0",
        "id": 42,
        "result": {"tools": [
            {"name": "test_server_ping", "description": "Health check", "inputSchema": {"type": "object"}},
            {"name": "test_server_status", "description": "Status", "inputSchema": {"type": "object"}},
        ]},
    }
    status = handle({
        "jsonrpc": "2.0",
        "id": 43,
        "method": "tools/call",
        "params": {"name": "test_server_status", "arguments": {}},
    })
    assert status == {
        "jsonrpc": "2.0",
        "id": 43,
        "result": {"content": [{
            "type": "text",
            "text": json.dumps({"name": "test_server", "ready": True}),
        }]},
    }


def test_rate_limiter_check():
    result = call_tool("fangbridge_rate_limiter", "rate_check", {"ip": "127.0.0.1"})
    assert result == {"allowed": True, "remaining": 99}


def test_auth_verify_rejects_invalid_token():
    result = call_tool("fangbridge_auth", "auth_verify", {"token": "invalid"})
    assert result == {"valid": False}


def test_dashboard_stato(monkeypatch):
    # Fase 30: dashboard is an HTTP daemon, not an MCP stdio server.
    import socket
    import threading

    def unexpected_side_effect(*args, **kwargs):
        raise AssertionError("dashboard import started a process or listener")

    monkeypatch.setattr(socket.socket, "bind", unexpected_side_effect)
    monkeypatch.setattr(socket.socket, "listen", unexpected_side_effect)
    monkeypatch.setattr(subprocess, "Popen", unexpected_side_effect)
    monkeypatch.setattr(subprocess, "run", unexpected_side_effect)
    monkeypatch.setattr(threading.Thread, "start", unexpected_side_effect)
    spec = importlib.util.spec_from_file_location("fangbridge_dashboard", BASE / "fangbridge_dashboard.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.PORT == 4203 and callable(mod.main)


def test_db_status():
    result = call_tool("fangbridge_db", "db_status")
    assert isinstance(result, dict)
    assert isinstance(result.get("project"), str) and result["project"]
    assert result["token_ok"] is False
    assert result["kinds"] == [
        "context", "tasks", "files", "snapshots", "notes", "decisions", "rollback",
    ]


def test_embed_wasm_uses_hash_fallback_offline(tmp_path):
    bootstrap = tmp_path / "bootstrap"
    bootstrap.mkdir()
    (bootstrap / "sitecustomize.py").write_text(_OFFLINE_MODEL_SITE, encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    env = _safe_env()
    env["HOME"] = str(home)
    env["PYTHONPATH"] = os.pathsep.join((str(bootstrap), env["PYTHONPATH"]))
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["FANGBRIDGE_OFFLINE_GUARD_LOG"] = str(home / "offline-guard.log")

    result = call_tool(
        "fangbridge_embed_wasm", "embed", {"text": "hello"}, env=env
    )
    guard_log = home / "offline-guard.log"
    assert not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
        f"embed server attempted an external/process side effect: "
        f"{guard_log.read_text(encoding='utf-8') if guard_log.exists() else ''}"
    )
    _assert_tool_success(result, "embed")
    assert result["method"] == "hash_fallback"
    assert result["dim"] == 384
    assert len(result["vec"]) == 384


def test_prompt_optimizer():
    result = call_tool(
        "fangbridge_prompt_optimizer", "prompt_token_count", {"prompt": "hello"}
    )
    assert isinstance(result, dict)
    assert result["text_length"] == len("hello")
    assert isinstance(result["estimated_tokens"], int)
    assert result["estimated_tokens"] > 0


@pytest.mark.skipif(
    not RUN_NETWORK_INTEGRATION,
    reason=(
        "os_network_status probes interfaces and connectivity; Owner: Andrea; remedy: run "
        "only in a separately approved network-integration gate"
    ),
)
def test_os_diag():
    result = call_tool("fangbridge_os", "os_network_status")
    _assert_tool_success(result, "os_network_status")


def test_dbus_bridge_success_with_local_busctl_stub(tmp_path):
    stub_dir = tmp_path / "bin"
    stub_dir.mkdir()
    busctl = stub_dir / "busctl"
    busctl.write_text("#!/bin/sh\nprintf 's\\\"stubbed\\\"\\n'\n", encoding="utf-8")
    busctl.chmod(0o755)
    env = _safe_env()
    home = tmp_path / "home"
    home.mkdir()
    env["HOME"] = str(home)
    env["PATH"] = str(stub_dir) + os.pathsep + env.get("PATH", "")
    result = call_tool(
        "fangbridge_dbus_bridge", "dbus_call",
        {"service": "org.freedesktop.DBus", "object_path": "/",
         "interface": "org.freedesktop.DBus", "method": "ListNames", "bus": "session"},
        env=env,
    )
    assert result["ok"] is True
    assert result["output"] == 's\\"stubbed\\"'
    assert result["bus"] == "session"


def test_dbus_bridge_invalid_bus_does_not_invoke_busctl(tmp_path):
    stub_dir = tmp_path / "bin"
    stub_dir.mkdir()
    marker = tmp_path / "busctl-invoked"
    busctl = stub_dir / "busctl"
    busctl.write_text(
        '#!/bin/sh\nprintf invoked > "$FANGBRIDGE_BUSCTL_MARKER"\n',
        encoding="utf-8",
    )
    busctl.chmod(0o755)
    home = tmp_path / "home"
    home.mkdir()
    env = _safe_env()
    env["HOME"] = str(home)
    env["PATH"] = str(stub_dir) + os.pathsep + env.get("PATH", "")
    env["FANGBRIDGE_BUSCTL_MARKER"] = str(marker)
    result = call_tool(
        "fangbridge_dbus_bridge",
        "dbus_call",
        {
            "service": "org.freedesktop.DBus",
            "object_path": "/",
            "interface": "org.freedesktop.DBus",
            "method": "ListNames",
            "bus": "invalid",
        },
        env=env,
    )
    assert result == {"ok": False, "error": "invalid bus: session|system"}
    assert not marker.exists(), "busctl was invoked for an invalid bus"


def test_dbus_bridge_rejects_invalid_bus_without_calling_busctl():
    result = call_tool(
        "fangbridge_dbus_bridge",
        "dbus_call",
        {
            "service": "org.freedesktop.DBus",
            "object_path": "/",
            "interface": "org.freedesktop.DBus",
            "method": "ListNames",
            "bus": "invalid",
        },
    )
    assert result == {"ok": False, "error": "invalid bus: session|system"}
