"""Tests for repository-local FangBridge servers — batch 1."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pytest

pytestmark = pytest.mark.slow  # Fase 29/30: >60s per-file, nightly
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "mcp-servers"
RUN_NETWORK_INTEGRATION = os.environ.get("FANGBRIDGE_RUN_NETWORK_INTEGRATION") == "1"
RUN_PROVIDER_INTEGRATION = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"

_ENGRAM_STUB_SITE = r'''
import json
import os
import socket
import subprocess
import urllib.request

def _blocked(*args, **kwargs):
    raise RuntimeError("external operations are blocked in the synthetic Engram test")

socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.socket.connect = _blocked
socket.socket.connect_ex = _blocked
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

def _stub_engram(args, *positional, **kwargs):
    argv = list(args) if isinstance(args, (list, tuple)) else [str(args)]
    if argv != ["/home/linuxbrew/.linuxbrew/bin/engram", "mcp"]:
        raise RuntimeError("unexpected subprocess in the synthetic Engram test")
    request = json.loads(kwargs.get("input", "{}"))
    assert request.get("method") == "tools/call"
    params = request.get("params", {})
    assert params.get("name") == "db_context_save"
    assert params.get("arguments", {}).get("summary") == "test session"
    response = {"jsonrpc": "2.0", "id": 1, "result": {"saved": True}}
    return subprocess.CompletedProcess(
        args, 0, stdout=json.dumps(response) + "\n", stderr=""
    )

subprocess.run = _stub_engram
subprocess.Popen = _blocked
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
    with TemporaryDirectory(prefix="fangbridge-batch1-home-") as home:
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
        "engram_search probes local Engram; Owner: Andrea; remedy: run only in a separately "
        "approved network-integration gate"
    ),
)
def test_engram_bridge_search():
    result = call_tool("fangbridge_engram_bridge", "engram_search", {"query": "test"})
    _assert_tool_success(result, "engram_search")


@pytest.mark.skipif(
    not RUN_NETWORK_INTEGRATION,
    reason=(
        "of_status probes local OpenFang; Owner: Andrea; remedy: run only in a separately "
        "approved network-integration gate"
    ),
)
def test_openfang_bridge_status():
    result = call_tool("fangbridge_openfang_bridge", "of_status")
    _assert_tool_success(result, "of_status")


@pytest.mark.skipif(
    not RUN_NETWORK_INTEGRATION,
    reason=(
        "unified_search may query local Engram; Owner: Andrea; remedy: run only in a separately "
        "approved network-integration gate"
    ),
)
def test_unified_search():
    result = call_tool("fangbridge_unified_search", "unified_search", {"query": "test"})
    _assert_tool_success(result, "unified_search")


def test_code_agent_review():
    result = call_tool(
        "fangbridge_code_agent",
        "code_review",
        {"filepath": str(BASE / "fangbridge_memory.py")},
    )
    assert isinstance(result, dict) and "gate" in result
    assert result["gate"]["file"].endswith("fangbridge_memory.py")
    gates = result["gate"]["gates"]
    assert {"size", "lines", "syntax", "complexity", "security"} <= set(gates)
    assert all(isinstance(gate.get("ok"), bool) for gate in gates.values())
    assert result["passed"] is result["gate"]["passed"]
    assert result["passed"] is all(gate["ok"] for gate in gates.values())
    assert result["ai_review"] == {
        "issues": [],
        "summary": "AI review not requested (include_ai=false)",
    }


def test_code_parser():
    result = call_tool(
        "fangbridge_code",
        "code_parse",
        {"filepath": str(BASE / "fangbridge_memory.py")},
    )
    assert isinstance(result, dict) and "error" not in result
    assert result["file"] == str(BASE / "fangbridge_memory.py")
    assert isinstance(result["functions"], list)
    assert isinstance(result["classes"], list)
    assert isinstance(result["lines"], int) and result["lines"] > 0


@pytest.mark.skipif(
    not RUN_PROVIDER_INTEGRATION,
    reason=(
        "code_generate invokes an LLM provider; Owner: Andrea; remedy: run only in a separately "
        "approved provider-integration gate"
    ),
)
def test_code_writer():
    result = call_tool(
        "fangbridge_writer",
        "code_generate",
        {"description": "write a function that returns 42", "provider": "deepseek"},
        timeout=30,
    )
    _assert_tool_success(result, "code_generate")


def test_doctor_diagnose():
    pytest.skip(
        "blocked: fangbridge_doctor diagnose hangs >90s in the historical Fase 20 check; "
        "Owner: Andrea; remedy: replace with a bounded offline fixture test before re-enabling"
    )
    result = call_tool("fangbridge_doctor", "doctor", {}, timeout=90)
    _assert_tool_success(result, "doctor")


def test_optimizer():
    result = call_tool("fangbridge_optimizer", "optimizer_cache_stats")
    assert isinstance(result, dict)
    assert set(result) == {
        "size", "hits", "misses", "hit_rate", "api_calls_saved",
        "estimated_tokens_saved",
    }
    for field in ("size", "hits", "misses", "api_calls_saved", "estimated_tokens_saved"):
        assert isinstance(result[field], int) and result[field] >= 0
    assert isinstance(result["hit_rate"], (int, float))
    assert 0 <= result["hit_rate"] <= 100
    assert result["estimated_tokens_saved"] == result["api_calls_saved"] * 10


def test_snapshot_lists_synthetic_fixture_with_limit(tmp_path):
    home = tmp_path / "home"
    snapshot_dir = home / ".deepseek" / "data" / "snapshots"
    snapshot_dir.mkdir(parents=True)
    fixture = {"timestamp": "2030-01-02T03:04:05", "ram": "synthetic"}
    (snapshot_dir / "snapshot-2030-01-02T03-04-05.json").write_text(
        json.dumps(fixture), encoding="utf-8"
    )
    env = _safe_env()
    env["HOME"] = str(home)
    result = call_tool(
        "fangbridge_snapshot", "snapshot_list", {"limit": 1}, env=env
    )
    assert result == [fixture]


def test_session_save_uses_synthetic_offline_engram(tmp_path):
    bootstrap = tmp_path / "bootstrap"
    bootstrap.mkdir()
    (bootstrap / "sitecustomize.py").write_text(_ENGRAM_STUB_SITE, encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    env = _safe_env()
    env["HOME"] = str(home)
    env["PYTHONPATH"] = os.pathsep.join((str(bootstrap), env["PYTHONPATH"]))

    result = call_tool(
        "fangbridge_session", "save_context", {"summary": "test session"}, env=env
    )
    _assert_tool_success(result, "save_context")
    assert result == {"saved": True}


def test_policy_check():
    result = call_tool(
        "fangbridge_policy", "policy_check",
        {"agent": "offline-test", "tool": "read"},
    )
    assert result == {
        "allowed": False,
        "reason": "policy unavailable: policy file missing",
    }


def test_contract_list():
    result = call_tool("fangbridge_contract", "list_contracts", {})
    _assert_tool_success(result, "list_contracts")
    assert {"memory_store", "agent_execution", "engram_save", "openfang_file"} <= set(result)


@pytest.mark.skipif(
    not RUN_PROVIDER_INTEGRATION,
    reason=(
        "planner_plan can dispatch to an LLM provider; Owner: Andrea; remedy: run only in a "
        "separately approved provider-integration gate"
    ),
)
def test_planner_plan():
    result = call_tool("fangbridge_planner", "planner_plan", {"goal": "simple test"}, timeout=30)
    _assert_tool_success(result, "planner_plan")
