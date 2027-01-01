"""Hermetic smoke tests for public legacy MCP subprocess servers."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "mcp-servers"
LEGACY_SERVERS = [
    "fangbridge_memory", "fangbridge_semantic_router",
    "fangbridge_balance_manager", "fangbridge_circuit_breaker",
    "fangbridge_error_boundary", "fangbridge_a2a", "fangbridge_epistemic",
    "fangbridge_sentinel", "fangbridge_predictive", "fangbridge_session",
]

_SITE_CUSTOMIZE = r'''
import os
import socket
import subprocess
import urllib.request

def _blocked(*args, **kwargs):
    log = os.environ.get("FANGBRIDGE_OFFLINE_GUARD_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write("blocked external/process call\\n")
    raise RuntimeError("network and child process access are disabled in this test")

def _offline_run(args, *positional, **kwargs):
    argv = list(args) if isinstance(args, (list, tuple)) else [str(args)]
    if (
        os.environ.get("FANGBRIDGE_OFFLINE_BALANCE_STUB") == "1"
        and args == "free -m|grep Mem|awk '{print $7}'"
        and kwargs == {"shell": True, "capture_output": True, "text": True, "timeout": 3}
    ):
        return subprocess.CompletedProcess(args, 0, stdout="2048\n", stderr="")
    if (
        os.environ.get("FANGBRIDGE_OFFLINE_PREDICTIVE_STUB") == "1"
        and argv == ["free", "-m"]
        and kwargs == {"shell": False, "capture_output": True, "text": True, "timeout": 3}
    ):
        return subprocess.CompletedProcess(
            args, 0, stdout="Mem: 32768 1024 30000 0 0 30000\n", stderr=""
        )
    return _blocked(*args, **kwargs)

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
socket.socket.sendto = _blocked
socket.create_connection = _blocked
socket.getaddrinfo = _blocked
urllib.request.urlopen = _blocked
urllib.request.urlretrieve = _blocked
subprocess.Popen = _blocked
subprocess.run = _offline_run
subprocess.call = _blocked
subprocess.check_call = _blocked
subprocess.check_output = _blocked
os.system = _blocked
os.popen = _blocked
for _entrypoint in (
    "fork", "forkpty", "execl", "execle", "execlp", "execlpe", "execv", "execve",
    "execvp", "execvpe", "posix_spawn", "posix_spawnp",
):
    if hasattr(os, _entrypoint):
        setattr(os, _entrypoint, _blocked)
try:
    import http.client
    http.client.HTTPConnection.connect = _blocked
except Exception:
    pass
'''


def _server_env(home: Path) -> dict[str, str]:
    bootstrap = home / "bootstrap"
    bootstrap.mkdir(parents=True, exist_ok=True)
    (bootstrap / "sitecustomize.py").write_text(_SITE_CUSTOMIZE, encoding="utf-8")
    return {
        "PATH": os.defpath,
        "HOME": str(home),
        "FANGBRIDGE_OFFLINE_GUARD_LOG": str(home / "offline-guard.log"),
        "PYTHONPATH": os.pathsep.join(
            (str(bootstrap), str(ROOT / "src"), str(BASE))
        ),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
    }


def _rpc_response(process: subprocess.CompletedProcess[str], expected_id: int = 1) -> dict:
    assert process.returncode == 0, process.stderr[-1000:]
    lines = [line for line in process.stdout.splitlines() if line.strip()]
    assert len(lines) == 1, f"Expected one JSON-RPC response, got {len(lines)}: {lines!r}"
    response = json.loads(lines[0])
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == expected_id
    assert ("result" in response) != ("error" in response)
    return response


def _call_server(path: Path, request: dict, home: Path) -> dict:
    env = _server_env(home)
    if path.stem == "fangbridge_balance_manager":
        env["FANGBRIDGE_OFFLINE_BALANCE_STUB"] = "1"
    elif path.stem == "fangbridge_predictive":
        env["FANGBRIDGE_OFFLINE_PREDICTIVE_STUB"] = "1"
    process = subprocess.run(
        [sys.executable, str(path)],
        input=json.dumps(request) + "\n",
        capture_output=True,
        text=True,
        timeout=10,
        cwd=ROOT,
        env=env,
    )
    guard_log = home / "offline-guard.log"
    assert not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
        f"{path.name} attempted an external/process side effect: "
        f"{guard_log.read_text(encoding='utf-8') if guard_log.exists() else ''}"
    )
    return _rpc_response(process)


class TestLegacyServers:
    @pytest.mark.parametrize("server", LEGACY_SERVERS)
    def test_server_tools_list(self, server, tmp_path):
        """Each checked-in legacy server returns a positive tools/list result."""
        path = BASE / f"{server}.py"
        assert path.is_file(), f"Declared legacy server is missing: {path.name}"
        response = _call_server(
            path,
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
            tmp_path / "home",
        )
        assert "result" in response
        tools = response["result"].get("tools")
        assert isinstance(tools, list) and tools, f"{server} returned no tools"
        names = [tool.get("name") for tool in tools]
        assert all(isinstance(name, str) and name for name in names)
        assert len(names) == len(set(names)), f"Duplicate tools in {server}: {names}"

    def test_memory_store_search_legacy(self, tmp_path):
        """Store and search one synthetic record in an isolated SQLite HOME."""
        path = BASE / "fangbridge_memory.py"
        home = tmp_path / "home"
        content = "fangbridge legacy synthetic search token"
        stored = _call_server(
            path,
            {
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "memory_store", "arguments": {"content": content}},
            },
            home,
        )
        assert "result" in stored
        stored_text = stored["result"]["content"][0]["text"]
        stored_payload = json.loads(stored_text)
        assert stored_payload["stored"] is True
        assert isinstance(stored_payload["id"], str) and stored_payload["id"]

        searched = _call_server(
            path,
            {
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "memory_search", "arguments": {"query": "synthetic search token"}},
            },
            home,
        )
        assert "result" in searched
        results = json.loads(searched["result"]["content"][0]["text"])
        assert isinstance(results, list)
        assert any(item.get("content") == content for item in results)
