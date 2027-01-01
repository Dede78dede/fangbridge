"""E2E Level 3: local MCP health plus explicitly gated deployment paths."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

pytestmark = pytest.mark.slow
ROOT = Path(__file__).resolve().parents[1]
MCP_SERVERS = ROOT / "mcp-servers"
NETWORK_PROFILE_ENABLED = os.environ.get("FANGBRIDGE_RUN_NETWORK_INTEGRATION") == "1"
PROVIDER_PROFILE_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"

_OFFLINE_SITE = r'''
import builtins
import io
import os
import socket
import subprocess
import urllib.request

def _blocked(*args, **kwargs):
    guard = os.environ.get("FANGBRIDGE_OFFLINE_GUARD_LOG")
    if guard:
        with builtins.open(guard, "a", encoding="utf-8") as handle:
            handle.write("unexpected external/process call\n")
    raise RuntimeError("external calls are disabled in the offline E2E test")

_real_open = builtins.open
def _offline_open(path, *args, **kwargs):
    if os.fspath(path) == "/proc/meminfo":
        return io.StringIO(
            "MemTotal: 8192000 kB\n"
            "MemFree: 4096000 kB\n"
            "MemAvailable: 4096000 kB\n"
            "SwapTotal: 1024000 kB\n"
            "SwapFree: 256000 kB\n"
        )
    return _real_open(path, *args, **kwargs)
builtins.open = _offline_open

_CLI_RESULTS = {"claude": False, "codex": False, "aider": True, "gemini": False, "cursor": False}
def _offline_run(args, *positional, **kwargs):
    if (
        isinstance(args, list)
        and len(args) == 2
        and args[0] == "which"
        and args[1] in _CLI_RESULTS
        and kwargs == {"capture_output": True, "text": True}
    ):
        available = _CLI_RESULTS[args[1]]
        stdout = "/offline/bin/" + args[1] + "\n" if available else ""
        return subprocess.CompletedProcess(args, 0 if available else 1, stdout=stdout, stderr="")
    return _blocked(args, *positional, **kwargs)

socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.gethostbyname = _blocked
socket.gethostbyaddr = _blocked
socket.socket.connect = _blocked
socket.socket.connect_ex = _blocked
socket.socket.bind = _blocked
socket.socket.listen = _blocked
socket.socket.accept = _blocked
socket.socket.send = _blocked
socket.socket.sendall = _blocked
socket.socket.sendto = _blocked
urllib.request.urlopen = _blocked
urllib.request.urlretrieve = _blocked
subprocess.run = _offline_run
subprocess.Popen = _blocked
subprocess.call = _blocked
subprocess.check_call = _blocked
subprocess.check_output = _blocked
os.system = _blocked
os.popen = _blocked
for _entrypoint in (
    "fork", "forkpty", "execl", "execle", "execlp", "execlpe", "execv", "execve",
    "execvp", "execvpe", "posix_spawn", "posix_spawnp", "spawnl", "spawnle",
    "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
):
    if hasattr(os, _entrypoint):
        setattr(os, _entrypoint, _blocked)
'''


def _server_env(home: str | Path, offline_guard: bool = True) -> dict[str, str]:
    """Use a synthetic HOME and host probes for standard offline MCP tests."""
    env = {
        "PATH": os.defpath,
        "HOME": str(home),
        "PYTHONPATH": str(ROOT / "src"),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if offline_guard:
        bootstrap = Path(home) / "offline-python"
        bootstrap.mkdir(parents=True, exist_ok=True)
        (bootstrap / "sitecustomize.py").write_text(_OFFLINE_SITE, encoding="utf-8")
        env["PYTHONPATH"] = os.pathsep.join((str(bootstrap), str(ROOT / "src")))
        env["FANGBRIDGE_OFFLINE_GUARD_LOG"] = str(Path(home) / "offline-guard.log")
    return env


def _engram_deployment_ready() -> bool:
    # Do not even probe loopback unless both deployment and network integration
    # have been explicitly enabled.
    if not NETWORK_PROFILE_ENABLED:
        return False
    if os.environ.get("FANG_ENGRAM_BRIDGE_FULL") != "1":
        return False
    try:
        with socket.create_connection(("127.0.0.1", 7437), timeout=0.25):
            return True
    except OSError:
        return False


ENGRAM_DEPLOYMENT_SKIP_REASON = (
    "richiede FANGBRIDGE_RUN_NETWORK_INTEGRATION=1, FANG_ENGRAM_BRIDGE_FULL=1 "
    "e Engram live su 127.0.0.1:7437; Owner: Andrea; remedy: eseguire solo in un "
    "gate deployment d'integrazione dedicato e approvato"
)


def call_mcp(
    server_path: str | Path,
    tool: str,
    args: dict | None = None,
    timeout: int = 60,
    home: str | Path | None = None,
    offline_guard: bool = True,
) -> dict:
    if home is None:
        with TemporaryDirectory(prefix="fangbridge-e2e3-home-") as temp_home:
            return call_mcp(server_path, tool, args, timeout, temp_home, offline_guard)
    request = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool, "arguments": args or {}},
    }) + "\n"
    completed = subprocess.run(
        [sys.executable, str(server_path)],
        input=request,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=_server_env(home, offline_guard),
        cwd=ROOT,
    )
    assert completed.returncode == 0, f"{server_path}/{tool} exited {completed.returncode}: {completed.stderr[:200]}"
    guard_log = Path(home) / "offline-guard.log"
    assert not offline_guard or not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
        f"{server_path}/{tool} attempted an external/process side effect"
    )
    responses = []
    for line in completed.stdout.splitlines():
        try:
            response = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(response, dict) and response.get("id") == 1:
            responses.append(response)
    assert len(responses) == 1, f"{server_path}/{tool} emitted {len(responses)} responses with id 1"
    response = responses[0]
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == 1
    assert ("result" in response) != ("error" in response)
    if "error" in response:
        return {"error": response["error"].get("message", "JSON-RPC error")}
    result = response["result"]
    assert isinstance(result, dict), f"{server_path}/{tool} result is not an object"
    assert result.get("isError") is not True, f"{server_path}/{tool} returned an MCP tool error"
    content = result.get("content", [])
    if content and isinstance(content[0], dict) and "text" in content[0]:
        try:
            value = json.loads(content[0]["text"])
            return value if isinstance(value, dict) else {"value": value}
        except json.JSONDecodeError:
            return {"text": content[0]["text"]}
    return result


class TestE2ELevel3:
    def test_orchestrator_health(self):
        result = call_mcp(MCP_SERVERS / "fangbridge_orchestrator_manager.py", "orch_health")
        assert result == {"pool_size": 0, "ram_mb": 4000, "pool": {}}

    def test_cli_detect_tools(self):
        result = call_mcp(MCP_SERVERS / "fangbridge_cli_orchestrator.py", "cli_detect")
        assert result == {
            "claude": False,
            "codex": False,
            "aider": True,
            "gemini_cli": False,
            "cursor": False,
        }

    @pytest.mark.skipif(
        not _engram_deployment_ready(),
        reason=ENGRAM_DEPLOYMENT_SKIP_REASON,
    )
    def test_memory_store_and_engram_sync(self):
        """Deployment-only memory store and sync to an explicitly enabled Engram."""
        with TemporaryDirectory(prefix="fangbridge-e2e3-deployment-home-") as home:
            memory_result = call_mcp(
                MCP_SERVERS / "fangbridge_memory.py",
                "memory_store",
                {"content": "E2E full system test observation"},
                home=home,
                offline_guard=False,
            )
            assert "error" not in memory_result

            engram_result = call_mcp(
                MCP_SERVERS / "fangbridge_engram_bridge.py",
                "engram_sync",
                timeout=240,
                home=home,
                offline_guard=False,
            )
            assert "error" not in engram_result

    @pytest.mark.skipif(
        not (PROVIDER_PROFILE_ENABLED and NETWORK_PROFILE_ENABLED),
        reason=(
            "roundtrip combina LLM provider e unified search/Engram; richiede "
            "FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1 e FANGBRIDGE_RUN_NETWORK_INTEGRATION=1; "
            "Owner: Andrea; remedy: eseguire soltanto in un gate integration separato e approvato"
        ),
    )
    def test_mcp_roundtrip_5_servers(self):
        servers = [
            ("fangbridge_memory.py", "memory_stats"),
            ("fangbridge_router_thin.py", "classify"),
            ("fangbridge_wikillm.py", "wiki_search"),
            ("fangbridge_unified_search.py", "unified_search"),
            ("fangbridge_sequential.py", "sequential_run"),
        ]
        for server, tool in servers:
            args = (
                {"query": "test"}
                if "search" in tool or "classify" in tool or "run" in tool
                else {}
            )
            result = call_mcp(MCP_SERVERS / server, tool, args, offline_guard=False)
            assert "error" not in result, f"{server}/{tool} failed: {result}"

    def test_orchestrator_and_memory_health_payloads_are_consistent(self):
        health = call_mcp(MCP_SERVERS / "fangbridge_orchestrator_manager.py", "orch_health")
        memory = call_mcp(MCP_SERVERS / "fangbridge_memory.py", "memory_stats")
        assert "error" not in health
        assert "error" not in memory
        assert isinstance(health.get("pool_size"), int)
        assert isinstance(health.get("ram_mb"), int) and health["ram_mb"] >= 0
        assert isinstance(health.get("pool"), dict)
        assert health["pool_size"] == len(health["pool"])
        assert isinstance(memory.get("total"), int) and memory["total"] >= 0
        assert isinstance(memory.get("hippocampal"), int) and memory["hippocampal"] >= 0
        assert isinstance(memory.get("neocortical"), int) and memory["neocortical"] >= 0
        assert memory["hippocampal"] + memory["neocortical"] <= memory["total"]
        assert isinstance(memory.get("cache_persisted"), int)
