"""Public-checkout smoke tests for the FangBridge Export MCP server."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SERVER_SCRIPT = REPOSITORY_ROOT / "mcp-servers" / "fangbridge_export.py"
PUBLIC_PYTHONPATH = os.pathsep.join(
    str(path)
    for path in (
        REPOSITORY_ROOT / "src",
        REPOSITORY_ROOT / "mcp-servers",
        REPOSITORY_ROOT / "hooks",
    )
)
_OFFLINE_SITE = '''
import os
import socket
import subprocess
import urllib.request

def _blocked(*args, **kwargs):
    log = os.environ.get("FANGBRIDGE_OFFLINE_GUARD_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write("blocked external/process call\\n")
    raise RuntimeError("blocked by offline MCP export test")

for name in ("create_connection", "getaddrinfo", "gethostbyname", "gethostbyaddr"):
    setattr(socket, name, _blocked)
for name in ("connect", "connect_ex"):
    setattr(socket.socket, name, _blocked)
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
for name in ("bind", "listen", "accept", "send", "sendall", "sendto"):
    setattr(socket.socket, name, _blocked)
urllib.request.urlopen = _blocked
urllib.request.urlretrieve = _blocked
subprocess.Popen = _blocked
subprocess.run = _blocked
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
'''


def _call_server(request: dict[str, Any], home: Path) -> dict[str, Any]:
    """Run the checked-in server with only repository imports and a temporary home."""
    home.mkdir(parents=True, exist_ok=True)
    offline_dir = home / "offline-python"
    offline_dir.mkdir(parents=True, exist_ok=True)
    (offline_dir / "sitecustomize.py").write_text(_OFFLINE_SITE, encoding="utf-8")
    env = {
        "HOME": str(home),
        "PATH": os.environ.get("PATH", ""),
        "PYTHONNOUSERSITE": "1",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "FANGBRIDGE_OFFLINE_GUARD_LOG": str(home / "offline-guard.log"),
        "PYTHONPATH": os.pathsep.join((str(offline_dir), PUBLIC_PYTHONPATH)),
    }
    completed = subprocess.run(
        [sys.executable, str(SERVER_SCRIPT)],
        input=json.dumps(request) + "\n",
        capture_output=True,
        text=True,
        timeout=15,
        cwd=REPOSITORY_ROOT,
        env=env,
        check=False,
    )
    guard_log = home / "offline-guard.log"
    assert not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
        f"export server attempted an external/process side effect: "
        f"{guard_log.read_text(encoding='utf-8') if guard_log.exists() else ''}"
    )
    assert completed.returncode == 0, completed.stderr
    responses = []
    for line in completed.stdout.splitlines():
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and candidate.get("id") == request.get("id"):
            responses.append(candidate)
    assert len(responses) == 1, (
        f"server returned {len(responses)} responses for id {request.get('id')}; "
        f"stderr={completed.stderr}"
    )
    response = responses[0]
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == request.get("id")
    assert ("result" in response) != ("error" in response)
    return response


def _success_result(response: dict[str, Any]) -> dict[str, Any]:
    assert "error" not in response, f"unexpected JSON-RPC error: {response['error']}"
    result = response.get("result")
    assert isinstance(result, dict), f"missing MCP result: {response}"
    assert result.get("isError") is not True, f"MCP tool returned isError: {result}"
    return result


def test_tools_list_exposes_export_tools(tmp_path: Path) -> None:
    response = _call_server(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        tmp_path,
    )

    tools = _success_result(response)["tools"]
    assert isinstance(tools, list)
    names = [tool["name"] for tool in tools]
    assert len(names) == len(set(names)), f"duplicate export tools: {names}"
    assert set(names) == {"export_memory", "export_config"}


def test_export_config_contains_public_defaults(tmp_path: Path) -> None:
    response = _call_server(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "export_config", "arguments": {}},
        },
        tmp_path,
    )

    data = json.loads(_success_result(response)["content"][0]["text"])
    assert data["webui.port"] == 8080


def test_export_memory_returns_public_shape(tmp_path: Path) -> None:
    response = _call_server(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "export_memory", "arguments": {}},
        },
        tmp_path,
    )

    data = json.loads(_success_result(response)["content"][0]["text"])
    assert {"tiers", "cache", "classic"} <= data.keys()
