"""Offline MCP contracts for repository-local public servers.

The former broad smoke matrix called mutating, provider, network, and
service-management tools with empty arguments and accepted JSON-RPC errors as
success. This suite exercises a small set of deterministic contracts instead;
provider/network integrations live in their explicit opt-in profiles.
"""
from __future__ import annotations

import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import types

import pytest

pytestmark = pytest.mark.slow
ROOT = Path(__file__).resolve().parents[1]
MCP_SERVERS = ROOT / "mcp-servers"

_OFFLINE_SITE = r'''
import os
import socket
import subprocess
import urllib.request

def _blocked(*args, **kwargs):
    guard_log = os.environ.get("FANGBRIDGE_OFFLINE_GUARD_LOG")
    if guard_log:
        with open(guard_log, "a", encoding="utf-8") as handle:
            handle.write("blocked external/process call\\n")
    raise RuntimeError("blocked by offline MCP envelope test")

socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.gethostbyname = _blocked
socket.gethostbyaddr = _blocked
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
socket.socket.accept = _blocked
socket.socket.send = _blocked
socket.socket.sendall = _blocked
socket.socket.sendto = _blocked
urllib.request.urlopen = _blocked
urllib.request.urlretrieve = _blocked
def _offline_run(args, *positional, **kwargs):
    argv = list(args) if isinstance(args, (list, tuple)) else [str(args)]
    wiki_dir = os.environ.get("FB_WIKI_DIR")
    if (
        os.environ.get("FANGBRIDGE_OFFLINE_WIKI_GIT_STUB") == "1"
        and wiki_dir
        and kwargs.get("cwd") == wiki_dir
    ):
        if argv == ["git", "init"]:
            os.makedirs(os.path.join(wiki_dir, ".git"), exist_ok=True)
            return subprocess.CompletedProcess(args, 0, stdout="synthetic wiki init", stderr="")
        if argv in (["git", "add", "-A"], ["git", "commit", "-m", "WikiLLM initialized"]):
            return subprocess.CompletedProcess(args, 0, stdout="synthetic wiki git", stderr="")
    wiki_query = os.environ.get("FANGBRIDGE_OFFLINE_WIKI_QUERY")
    wiki_result = os.environ.get("FANGBRIDGE_OFFLINE_WIKI_RESULT")
    if (
        wiki_dir and wiki_query is not None and wiki_result
        and argv == ["grep", "-rli", wiki_query, wiki_dir, "--include=*.md"]
        and kwargs.get("cwd") is None
    ):
        return subprocess.CompletedProcess(args, 0, stdout=wiki_result + "\n", stderr="")
    if (
        os.environ.get("FANGBRIDGE_OFFLINE_DBUS_STUB") == "1"
        and argv == ["busctl", "--user", "call", "org.freedesktop.DBus", "/", "org.freedesktop.DBus", "ListNames"]
    ):
        return subprocess.CompletedProcess(args, 0, stdout='s "stubbed"\n', stderr="")
    return _blocked(*args, **kwargs)

subprocess.run = _offline_run
subprocess.Popen = _blocked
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
if os.environ.get("FANGBRIDGE_OFFLINE_SYSTEMOPS_STUB") == "1":
    import fangbridge.agents.system_ops as _system_ops

    class _SyntheticSystemOps:
        def __str__(self):
            return "synthetic-systemops-instance"

    _system_ops.SystemOps = _SyntheticSystemOps
'''


def _isolated_env(home: Path) -> dict[str, str]:
    """Give child MCP servers only a temporary HOME and a minimal runtime env."""
    env = {
        key: os.environ[key]
        for key in ("PATH", "SYSTEMROOT", "WINDIR", "TMP", "TEMP", "TMPDIR", "LANG", "LC_ALL")
        if key in os.environ
    }
    env["HOME"] = str(home)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["PYTHONPATH"] = os.pathsep.join((str(ROOT / "src"), str(MCP_SERVERS)))
    return env


def _call(
    server: str,
    method: str,
    params: dict,
    home: Path,
    *,
    stub_external=True,
    extra_env: dict[str, str] | None = None,
) -> dict:
    home.mkdir(parents=True, exist_ok=True)
    env = _isolated_env(home)
    if stub_external:
        stub_dir = home / "offline-python"
        stub_dir.mkdir(parents=True, exist_ok=True)
        (stub_dir / "sitecustomize.py").write_text(_OFFLINE_SITE, encoding="utf-8")
        env["FANGBRIDGE_OFFLINE_GUARD_LOG"] = str(home / "offline-guard.log")
        env["PYTHONPATH"] = os.pathsep.join(
            (str(stub_dir), str(ROOT / "src"), str(MCP_SERVERS))
        )
    if extra_env:
        env.update(extra_env)
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params,
    }
    completed = subprocess.run(
        [sys.executable, str(MCP_SERVERS / f"{server}.py")],
        input=json.dumps(request) + "\n",
        capture_output=True,
        text=True,
        timeout=15,
        env=env,
        cwd=ROOT,
    )
    if stub_external:
        guard_log = home / "offline-guard.log"
        assert not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
            f"{server} attempted an external/process side effect: "
            f"{guard_log.read_text(encoding='utf-8') if guard_log.exists() else ''}"
        )
    assert completed.returncode == 0, (
        f"{server} exited {completed.returncode}; stderr={completed.stderr[-500:]}"
    )
    responses = []
    for line in completed.stdout.splitlines():
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and candidate.get("id") == 1:
            responses.append(candidate)
    assert len(responses) == 1, f"{server} returned {len(responses)} matching JSON-RPC responses"
    response = responses[0]
    assert response.get("jsonrpc") == "2.0"
    assert ("result" in response) != ("error" in response)
    return response


def _call_many(
    server: str,
    requests: list[dict],
    home: Path,
    *,
    stub_external: bool = True,
    extra_env: dict[str, str] | None = None,
) -> list[dict]:
    home.mkdir(parents=True, exist_ok=True)
    env = _isolated_env(home)
    if stub_external:
        stub_dir = home / "offline-python"
        stub_dir.mkdir(parents=True, exist_ok=True)
        (stub_dir / "sitecustomize.py").write_text(_OFFLINE_SITE, encoding="utf-8")
        env["FANGBRIDGE_OFFLINE_GUARD_LOG"] = str(home / "offline-guard.log")
        env["PYTHONPATH"] = os.pathsep.join(
            (str(stub_dir), str(ROOT / "src"), str(MCP_SERVERS))
        )
    if extra_env:
        env.update(extra_env)
    completed = subprocess.run(
        [sys.executable, str(MCP_SERVERS / f"{server}.py")],
        input="\n".join(json.dumps(request) for request in requests) + "\n",
        capture_output=True,
        text=True,
        timeout=15,
        env=env,
        cwd=ROOT,
    )
    if stub_external:
        guard_log = home / "offline-guard.log"
        assert not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
            f"{server} attempted an external/process side effect: "
            f"{guard_log.read_text(encoding='utf-8') if guard_log.exists() else ''}"
        )
    assert completed.returncode == 0, (
        f"{server} exited {completed.returncode}; stderr={completed.stderr[-500:]}"
    )
    responses = []
    for line in completed.stdout.splitlines():
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and candidate.get("id") in {
            request["id"] for request in requests
        }:
            responses.append(candidate)
    assert [response.get("id") for response in responses] == [
        request["id"] for request in requests
    ], f"{server} returned unexpected response IDs: {responses}"
    for response in responses:
        assert response.get("jsonrpc") == "2.0"
        assert ("result" in response) != ("error" in response)
    return responses


def _tool_payload(response: dict) -> dict:
    assert "error" not in response, f"unexpected JSON-RPC error: {response['error']}"
    result = response.get("result")
    assert isinstance(result, dict), f"missing MCP result: {response}"
    assert result.get("isError") is not True, f"unexpected tool-level error: {result}"
    content = result.get("content", [])
    assert content and isinstance(content[0].get("text"), str), f"missing tool text: {result}"
    return json.loads(content[0]["text"])


# Each empty-input case has an explicit contract. ``success`` names the expected
# payload fields; ``rpc_error`` pins the exact JSON-RPC code/message.
EMPTY_ARGUMENT_CASES = [
    ("fangbridge_contract", "memory_search", "contract-memory-search", "rpc_error", -32601, "Unknown"),
    ("fangbridge_optimizer", "memory_search", "optimizer-memory-search", "rpc_error", -32601, "Not found"),
    ("fangbridge_policy", "policy_check", "policy-check", "success", "allowed", False),
    ("fangbridge_router_thin", "classify", "router-classify", "success", "domain", "general"),
    ("fangbridge_unified_search", "memory_search", "unified-memory-search", "rpc_error", -32601, "Not found"),
]


@pytest.mark.parametrize("case", EMPTY_ARGUMENT_CASES, ids=[case[2] for case in EMPTY_ARGUMENT_CASES])
def test_empty_arguments_have_explicit_tool_outcome(case, tmp_path):
    server, tool, case_id, outcome, field, expected = case
    response = _call(
        server, "tools/call", {"name": tool, "arguments": {}},
        tmp_path / case_id, stub_external=True,
    )
    assert response.get("jsonrpc") == "2.0", case_id
    assert response.get("id") == 1, case_id
    if outcome == "rpc_error":
        assert response.get("error") == {"code": field, "message": expected}, case_id
        return

    payload = _tool_payload(response)
    if field == "exact_text":
        assert response["result"]["content"][0]["text"] == expected, case_id
    else:
        assert payload.get(field) == expected, case_id
    assert response["result"].get("isError", False) is False, case_id


HISTORIC_RPC_ERROR_CASES = [
    ("fangbridge_consciousness", "llm_gateway_status", {}, -32601, "Not found"),
    ("fangbridge_dbus_bridge", "llm_gateway_call", {}, -32601, "Not found"),
    ("fangbridge_db", "__key__", {}, -32601, "Method not found"),
    ("fangbridge_engram_bridge", "memory_store", {}, -32601, "legacy tool disabled in core slim"),
    ("fangbridge_hands", "a2a_route", {}, -32601, "Not found"),
    ("fangbridge_orchestrator", "llm_gateway_call", {}, -32601, "Unknown"),
    ("fangbridge_planner", "llm_gateway_call", {}, -32601, "Not found"),
    ("fangbridge_prompt_optimizer", "llm_gateway_call", {}, -32601, "Not found"),
    ("fangbridge_session", "mem_save", {}, -32601, "Not found"),
    ("fangbridge_writer", "llm_gateway_call", {}, -32601, "Not found"),
    ("fangbridge_circuit_breaker", "breaker_check", {}, -32602, "name required string"),
    ("fangbridge_orchestrator_manager", "orch_warm", {}, -32602, "name required string"),
]


@pytest.mark.parametrize(
    "server,tool,arguments,code,message",
    HISTORIC_RPC_ERROR_CASES,
    ids=[f"{server}-{tool}" for server, tool, *_ in HISTORIC_RPC_ERROR_CASES],
)
def test_historic_callsite_has_exact_expected_rpc_error(
    server, tool, arguments, code, message, tmp_path
):
    response = _call(
        server,
        "tools/call",
        {"name": tool, "arguments": arguments},
        tmp_path / f"{server}-{tool}",
        stub_external=True,
    )
    assert response == {
        "jsonrpc": "2.0",
        "id": 1,
        "error": {"code": code, "message": message},
    }


def test_historic_code_agent_callsite_returns_exact_unknown_tool_payload(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_code_agent", "fangbridge_code_agent_unknown_tool", tmp_path / "code-agent-home", monkeypatch
    )
    monkeypatch.setattr(module, "_ram_ok", lambda: True)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    response = _direct_tool(module, "llm_gateway_call", {})
    assert response == {
        "jsonrpc": "2.0",
        "id": 17,
        "result": {
            "content": [
                {"type": "text", "text": '{"error": "unknown tool"}'}
            ]
        },
    }


def test_historic_sentinel_callsite_returns_exact_unknown_tool_payload(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_sentinel", "fangbridge_sentinel_unknown_tool", tmp_path / "sentinel-home", monkeypatch
    )
    monkeypatch.setattr(module, "_ram_ok", lambda: True)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    response = _direct_tool(module, "predictive_scan", {})
    assert response == {
        "jsonrpc": "2.0",
        "id": 17,
        "result": {
            "content": [
                {"type": "text", "text": '{"error": "unknown tool"}'}
            ]
        },
    }


def test_historic_predictive_callsite_returns_exact_jsonrpc_error(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_predictive", "fangbridge_predictive_unknown_tool", tmp_path / "predictive-home", monkeypatch
    )
    monkeypatch.setattr(module, "_ram_ok", lambda: True)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    response = _direct_tool(module, "memory_store", {})
    assert response == {
        "jsonrpc": "2.0",
        "id": 17,
        "error": {"code": -32601, "message": "Not found"},
    }


def test_telegram_send_without_credentials_is_exact_offline_outcome(tmp_path):
    response = _call(
        "fangbridge_telegram_gateway",
        "tools/call",
        {"name": "telegram_send", "arguments": {"msg": "synthetic offline message"}},
        tmp_path / "telegram-no-credentials",
    )
    assert _tool_payload(response) == {"sent": False, "error": "not configured"}


def _load_server_module(server: str, module_name: str, home: Path, monkeypatch):
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.syspath_prepend(str(ROOT / "src"))
    spec = importlib.util.spec_from_file_location(
        module_name, MCP_SERVERS / f"{server}.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _direct_tool(module, name: str, arguments: dict) -> dict:
    return module.handle(
        {
            "jsonrpc": "2.0",
            "id": 17,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )


def test_code_parse_returns_exact_structure_for_synthetic_python_file(tmp_path, monkeypatch):
    source = tmp_path / "synthetic.py"
    source.write_text(
        "def synthetic(value):\n    return value\n\nclass Synthetic:\n    pass\n",
        encoding="utf-8",
    )
    module = _load_server_module(
        "fangbridge_code", "fangbridge_code_parse_synthetic", tmp_path / "code-home", monkeypatch
    )

    response = _direct_tool(module, "code_parse", {"filepath": str(source)})

    assert response.get("jsonrpc") == "2.0" and response.get("id") == 17
    assert _tool_payload(response) == {
        "file": str(source),
        "functions": ["synthetic"],
        "classes": ["Synthetic"],
        "lines": 2,
    }


def test_quality_complexity_returns_exact_contract_for_synthetic_code(tmp_path):
    response = _call(
        "fangbridge_code_quality",
        "tools/call",
        {
            "name": "quality_complexity",
            "arguments": {
                "code": "def score(value):\n    if value:\n        return value + 1\n    return 0"
            },
        },
        tmp_path / "quality-complexity",
    )

    assert _tool_payload(response) == {
        "grade": "A",
        "score": 100.0,
        "indicators": {
            "cyclomatic": 2,
            "volume": 11.6,
            "lines": 4,
            "functions": 1,
            "classes": 0,
            "maintainability": 100.0,
        },
    }


def test_a2a_call_uses_synthetic_remote_result(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_a2a", "fangbridge_a2a_synthetic_call", tmp_path / "a2a-home", monkeypatch
    )
    calls = []

    def synthetic_call(server, tool, arguments):
        calls.append((server, tool, arguments))
        return True, {"value": "synthetic-result"}

    monkeypatch.setattr(module, "call_mcp", synthetic_call)
    response = _direct_tool(
        module,
        "a2a_call",
        {"server": "synthetic-server", "tool": "fixture_ping", "args": {"value": "input"}},
    )
    assert calls == [
        ("synthetic-server", "fixture_ping", {"value": "input"})
    ]
    assert _tool_payload(response) == {
        "ok": True,
        "result": {"value": "synthetic-result"},
    }


def test_auth_create_key_is_confined_to_temporary_home(tmp_path):
    home = tmp_path / "auth-home"
    response = _call(
        "fangbridge_auth",
        "tools/call",
        {"name": "auth_create_key", "arguments": {"tenant_id": "synthetic-tenant"}},
        home,
    )
    payload = _tool_payload(response)
    assert payload["tenant"] == "synthetic-tenant"
    assert payload["role"] == "viewer"
    assert payload["key"].startswith("fb_")
    assert len(payload["key"]) > 32
    assert (home / ".deepseek" / "data").is_dir()


def test_audit_record_and_query_round_trip_only_in_temporary_home(tmp_path):
    home = tmp_path / "audit-home"
    params = {"fixture": "synthetic-audit"}
    recorded = _call(
        "fangbridge_audit",
        "tools/call",
        {
            "name": "audit_record",
            "arguments": {
                "agent": "s6-fixture",
                "tool": "fixture_ping",
                "params": params,
            },
        },
        home,
    )
    recorded_payload = _tool_payload(recorded)
    assert recorded_payload["recorded"] is True
    assert isinstance(recorded_payload["timestamp"], str)

    queried = _call(
        "fangbridge_audit",
        "tools/call",
        {
            "name": "audit_query",
            "arguments": {"agent": "s6-fixture", "tool": "fixture_ping", "limit": 10},
        },
        home,
    )
    rows = _tool_payload(queried)
    assert len(rows) == 1
    assert rows[0]["agent"] == "s6-fixture"
    assert rows[0]["tool"] == "fixture_ping"
    assert rows[0]["params_hash"] == hashlib.sha256(
        json.dumps(params).encode()
    ).hexdigest()[:16]
    assert rows[0]["result_hash"] is None
    assert rows[0]["allowed"] is True
    assert rows[0]["duration_ms"] == 0.0
    assert (home / ".deepseek" / "data" / "audit.db").is_file()


def test_systemops_sys_health_dispatches_through_jsonrpc_stdio(tmp_path):
    response = _call(
        "fangbridge_systemops",
        "tools/call",
        {"name": "sys_health", "arguments": {}},
        tmp_path / "systemops-home",
        extra_env={"FANGBRIDGE_OFFLINE_SYSTEMOPS_STUB": "1"},
    )
    assert response == {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "content": [
                {
                    "type": "text",
                    "text": '"synthetic-systemops-instance"',
                }
            ]
        },
    }


@pytest.mark.parametrize(
    ("server", "tool"),
    [
        pytest.param(
            "fangbridge_dashboard", "memory_stats",
            marks=pytest.mark.skip(
                reason=(
                    "deployment-only persistent HTTP listener, not MCP stdio; Owner: Andrea; "
                    "remedy: cover the endpoint in a separate approved deployment gate"
                )
            ),
        ),
        pytest.param(
            "fangbridge_tui_bridge", "memory_stats",
            marks=pytest.mark.skip(
                reason=(
                    "deployment-only persistent TUI listener, not MCP stdio; Owner: Andrea; "
                    "remedy: cover the endpoint in a separate approved deployment gate"
                )
            ),
        ),
    ],
    ids=["dashboard-listener", "tui-listener"],
)
def test_historic_non_stdio_callsite_is_explicitly_deployment_only(server, tool):
    pytest.fail(f"{server}/{tool} needs its separately classified deployment contract")


def test_openfang_unknown_legacy_tool_returns_exact_rpc_error(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.syspath_prepend(str(MCP_SERVERS))
    module = _load_server_module(
        "fangbridge_openfang_bridge",
        "fangbridge_openfang_bridge_legacy_contract",
        tmp_path / "openfang-home",
        monkeypatch,
    )
    response = module.OpenFangBridge().handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "hand_security_watchdog", "arguments": {}},
        }
    )
    assert response == {
        "jsonrpc": "2.0",
        "id": 1,
        "error": {"code": -32601, "message": "Unknown: hand_security_watchdog"},
    }


def test_balance_status_is_stubbed_before_monitor_thread_starts(tmp_path, monkeypatch):
    threading = __import__("threading")

    class InertThread:
        def __init__(self, *args, **kwargs):
            pass

        def start(self):
            pass

    monkeypatch.setattr(threading, "Thread", InertThread)
    module = _load_server_module(
        "fangbridge_balance_manager", "fangbridge_balance_manager_synthetic", tmp_path / "balance-home", monkeypatch
    )
    monkeypatch.setattr(module, "free_ram", lambda: 2048)
    response = _direct_tool(module, "balance_status", {})
    assert _tool_payload(response) == {
        "state": "NORMAL",
        "ram_mb": 2048,
        "config": module.STATE_CONFIG["NORMAL"],
        "transitions": 0,
    }


def test_chrome_status_uses_synthetic_empty_process_inventory(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_chrome_manager", "fangbridge_chrome_manager_synthetic", tmp_path / "chrome-home", monkeypatch
    )
    monkeypatch.setattr(module, "_chrome_processes", lambda: [])
    response = _direct_tool(module, "chrome_status", {})
    assert _tool_payload(response) == {"running": False, "pids": 0, "state": "dead"}


def test_cli_detect_uses_exact_synthetic_which_results(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_cli_orchestrator", "fangbridge_cli_orchestrator_synthetic", tmp_path / "cli-home", monkeypatch
    )
    calls = []
    available = {"claude", "gemini"}

    def synthetic_which(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 0 if argv[1] in available else 1, "", "")

    monkeypatch.setattr(module, "subprocess", types.SimpleNamespace(run=synthetic_which))
    response = _direct_tool(module, "cli_detect", {})
    assert _tool_payload(response) == {
        "claude": True,
        "codex": False,
        "aider": False,
        "gemini_cli": True,
        "cursor": False,
    }
    assert [argv for argv, _ in calls] == [
        ["which", "claude"], ["which", "codex"], ["which", "aider"],
        ["which", "gemini"], ["which", "cursor"],
    ]


def test_cross_inject_dispatch_uses_synthetic_memory_context(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_cross", "fangbridge_cross_synthetic", tmp_path / "cross-home", monkeypatch
    )
    calls = []

    def synthetic_context(prompt):
        calls.append(prompt)
        return "synthetic enriched prompt"

    monkeypatch.setattr(module, "inject_memory_context", synthetic_context)
    response = _direct_tool(module, "cross_inject", {"prompt": "synthetic prompt"})
    assert calls == ["synthetic prompt"]
    assert _tool_payload(response) == {"enriched": "synthetic enriched prompt"}


def test_cross_pipeline_dispatch_uses_synthetic_pipeline_result(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_cross_level", "fangbridge_cross_level_synthetic", tmp_path / "cross-level-home", monkeypatch
    )
    calls = []

    def synthetic_pipeline(name, context):
        calls.append((name, context))
        return {"pipeline": name, "steps": 1, "result": "synthetic"}

    monkeypatch.setattr(module, "execute_pipeline", synthetic_pipeline)
    response = _direct_tool(
        module, "cross_pipeline", {"name": "synthetic-pipeline", "context": {"seed": 3}}
    )
    assert calls == [("synthetic-pipeline", {"seed": 3})]
    assert _tool_payload(response) == {
        "pipeline": "synthetic-pipeline", "steps": 1, "result": "synthetic"
    }


def test_diag_call_uses_synthetic_diagnostic_payload(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_diag", "fangbridge_diag_synthetic", tmp_path / "diag-home", monkeypatch
    )
    monkeypatch.setattr(module, "diagnose", lambda: {"status": "synthetic-ok", "checks": 2})
    response = _direct_tool(module, "fangbridge_diag", {})
    assert _tool_payload(response) == {"status": "synthetic-ok", "checks": 2}


def test_edge_detect_returns_exact_synthetic_profile(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_edge_mode", "fangbridge_edge_mode_synthetic", tmp_path / "edge-home", monkeypatch
    )
    monkeypatch.setattr(
        module, "detect_profile", lambda: ("standard", {"description": "synthetic profile"}, 2048)
    )
    response = _direct_tool(module, "edge_detect", {})
    assert _tool_payload(response) == {
        "profile": "standard", "ram_mb": 2048, "description": "synthetic profile"
    }


def test_error_health_uses_synthetic_system_metrics(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_error_boundary", "fangbridge_error_boundary_synthetic", tmp_path / "error-boundary-home", monkeypatch
    )
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    monkeypatch.setattr(module, "can_proceed", lambda: (True, "synthetic-ready"))
    monkeypatch.setattr(module, "free_ram", lambda: 1200)
    monkeypatch.setattr(module, "swap_used", lambda: 64)
    monkeypatch.setattr(module, "load", lambda: 0.5)
    response = _direct_tool(module, "error_health", {})
    assert _tool_payload(response) == {
        "ram_mb": 1200,
        "swap_mb": 64,
        "load": 0.5,
        "can_proceed": True,
        "reason": "synthetic-ready",
    }


def test_fire_dispatch_uses_synthetic_dispatch_result(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_fireforget", "fangbridge_fireforget_synthetic", tmp_path / "fireforget-home", monkeypatch
    )
    calls = []

    def synthetic_dispatch(server, tool, args):
        calls.append((server, tool, args))
        return {"task_id": "synthetic-task", "status": "queued"}

    monkeypatch.setattr(module, "dispatch", synthetic_dispatch)
    response = _direct_tool(
        module, "fire_dispatch", {"server": "synthetic-server", "tool": "fixture_ping", "args": {"x": 1}}
    )
    assert calls == [("synthetic-server", "fixture_ping", {"x": 1})]
    assert _tool_payload(response) == {"task_id": "synthetic-task", "status": "queued"}


def test_hotreload_missing_server_returns_exact_local_error(tmp_path):
    response = _call(
        "fangbridge_hotreload",
        "tools/call",
        {"name": "hotreload_server", "arguments": {"server": "synthetic-missing"}},
        tmp_path / "hotreload-home",
    )
    assert _tool_payload(response) == {"error": "Server not found: synthetic-missing"}


def test_log_info_writes_exact_payload_only_under_temporary_home(tmp_path, monkeypatch):
    home = tmp_path / "logging-home"
    module = _load_server_module(
        "fangbridge_logging", "fangbridge_logging_synthetic", home, monkeypatch
    )
    monkeypatch.setattr(module, "get_request_uuid", lambda: "synthetic-uuid")
    module.time = types.SimpleNamespace(time=lambda: 1700000000.0)
    payload = {
        "status": "ok",
        "entry": {
            "level": "INFO",
            "ts": 1700000000.0,
            "msg": "synthetic log entry",
            "uuid": "synthetic-uuid",
            "trace_id": "synthetic-uuid",
            "target": "fangbridge::core",
            "service": "fangbridge",
        },
    }
    response = _direct_tool(
        module, "log_info", {"msg": "synthetic log entry"}
    )

    assert response == {
        "jsonrpc": "2.0",
        "id": 17,
        "result": {
            "content": [{"type": "text", "text": json.dumps(payload)}]
        },
    }
    log_file = home / ".deepseek" / "logs" / "fangbridge.log"
    assert json.loads(log_file.read_text(encoding="utf-8")) == payload["entry"]


def test_os_network_status_dispatch_uses_synthetic_result(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_os", "fangbridge_os_synthetic", tmp_path / "os-home", monkeypatch
    )
    monkeypatch.setattr(
        module,
        "network_status",
        lambda: {"online": False, "interface": "synthetic0", "ip": "192.0.2.1", "last_event": "none", "dns": ""},
    )
    response = _direct_tool(module, "os_network_status", {})
    assert _tool_payload(response) == {
        "online": False, "interface": "synthetic0", "ip": "192.0.2.1", "last_event": "none", "dns": ""
    }


def test_pr_create_dispatch_uses_synthetic_gh_result(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_pr_automation", "fangbridge_pr_automation_synthetic", tmp_path / "pr-home", monkeypatch
    )
    calls = []

    def synthetic_run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 0, stdout="synthetic-s6-branch\n", stderr="")

    monkeypatch.setattr(module, "subprocess", types.SimpleNamespace(run=synthetic_run))
    gh_calls = []

    def synthetic_gh(*args):
        gh_calls.append(args)
        return {"ok": True, "stdout": "https://example.invalid/pr/1", "stderr": ""}

    monkeypatch.setattr(module, "gh", synthetic_gh)
    response = _direct_tool(
        module, "pr_create", {"title": "Synthetic PR", "body": "Offline fixture"}
    )
    assert calls[0][0] == ["git", "branch", "--show-current"]
    assert gh_calls == [
        ("pr", "create", "--title", "Synthetic PR", "--body", "Offline fixture", "--base", "master", "--head", "synthetic-s6-branch")
    ]
    assert _tool_payload(response) == {
        "ok": True, "stdout": "https://example.invalid/pr/1", "stderr": ""
    }


def test_rate_check_returns_exact_first_request_quota(tmp_path):
    response = _call(
        "fangbridge_rate_limiter",
        "tools/call",
        {"name": "rate_check", "arguments": {"ip": "198.51.100.77"}},
        tmp_path / "rate-limiter-home",
    )
    assert _tool_payload(response) == {"allowed": True, "remaining": 99}


def test_snapshot_take_dispatch_uses_synthetic_snapshot(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_snapshot", "fangbridge_snapshot_synthetic", tmp_path / "snapshot-home", monkeypatch
    )
    expected = {"saved": "synthetic-ts", "file": "synthetic-path", "metrics": {"ram": "synthetic"}}
    monkeypatch.setattr(module, "take", lambda: expected)
    assert module.handler("snapshot_take", {}) == expected


def test_unified_state_uses_stubbed_local_probe_results(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_unified", "fangbridge_unified_synthetic", tmp_path / "unified-home", monkeypatch
    )
    calls = []

    def synthetic_run(command):
        calls.append(command)
        return f"synthetic-{len(calls)}"

    monkeypatch.setattr(module, "_run", synthetic_run)
    monkeypatch.setattr(module, "time", types.SimpleNamespace(strftime=lambda _fmt: "2026-12-31 00:00:00"))
    response = _direct_tool(module, "stato", {})
    payload = _tool_payload(response)
    assert payload == {
        "timestamp": "2026-12-31 00:00:00",
        "system": {
            "ram": "synthetic-1", "disk": "synthetic-2", "swap": "synthetic-3",
            "load": "synthetic-4", "processes": "synthetic-5", "uptime": "synthetic-6",
            "temperature": "synthetic-7",
        },
        "network": {"status": "synthetic-8", "interface_ip": "synthetic-9"},
        "services": {
            "gateway": "❌ synthetic-10", "memory": "❌ synthetic-11",
            "openfang": "❌ synthetic-12", "dashboard_timer": "❌ synthetic-13",
        },
        "fangbridge": {
            "mcp_servers": 17, "llm_providers": 4, "router_rules": 25,
            "snapshots_stored": 0, "journal_size": "synthetic-14",
        },
    }
    assert len(calls) == 14


@pytest.mark.parametrize(
    ("server", "factory_name", "tool", "expected"),
    [
        (
            "fangbridge_distillation",
            "DistillationChain",
            "distill_run",
            {"query": "synthetic offline wrapper query", "pattern": "distillation"},
        ),
        (
            "fangbridge_mixture",
            "MixtureChain",
            "mixture_run",
            {"query": "synthetic offline wrapper query", "pattern": "mixture"},
        ),
        (
            "fangbridge_roma",
            "ROMAChain",
            "roma_run",
            {"task": "synthetic offline wrapper query", "pattern": "roma"},
        ),
        (
            "fangbridge_sequential",
            "standard_chain",
            "sequential_run",
            {"query": "synthetic offline wrapper query", "stop_reason": "completed"},
        ),
    ],
    ids=["distillation", "mixture", "roma", "sequential"],
)
def test_pattern_mcp_wrapper_dispatches_to_synthetic_chain(
    server, factory_name, tool, expected, tmp_path, monkeypatch
):
    module = _load_server_module(
        server, f"{server}_offline_wrapper_test", tmp_path / server, monkeypatch
    )

    class SyntheticResult:
        def to_dict(self):
            return expected

    class SyntheticChain:
        async def run(self, query):
            assert query == "synthetic offline wrapper query"
            if server == "fangbridge_sequential":
                return SyntheticResult()
            return expected

    monkeypatch.setattr(
        module, factory_name, lambda *_args, **_kwargs: SyntheticChain()
    )
    response = module.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": tool,
                "arguments": {"query": "synthetic offline wrapper query"},
            },
        }
    )
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == 1
    assert "error" not in response, f"unexpected JSON-RPC error: {response.get('error')}"
    assert _tool_payload(response) == expected


def test_wiki_search_uses_synthetic_git_and_grep_results(tmp_path):
    home = tmp_path / "wiki-home"
    wiki_dir = home / ".deepseek" / "wiki"
    wiki_dir.mkdir(parents=True)
    entry = wiki_dir / "synthetic.md"
    entry.write_text("synthetic page\nonly for offline MCP test\n", encoding="utf-8")
    response = _call(
        "fangbridge_wikillm",
        "tools/call",
        {"name": "wiki_search", "arguments": {"query": "synthetic marker"}},
        home,
        extra_env={
            "FB_WIKI_DIR": str(wiki_dir),
            "FANGBRIDGE_OFFLINE_WIKI_GIT_STUB": "1",
            "FANGBRIDGE_OFFLINE_WIKI_QUERY": "synthetic marker",
            "FANGBRIDGE_OFFLINE_WIKI_RESULT": str(entry),
        },
    )
    assert _tool_payload(response) == [
        {"file": "synthetic.md", "snippet": "synthetic page\nonly for offline MCP test\n"}
    ]


def test_dbus_call_uses_only_exact_synthetic_busctl_stub(tmp_path):
    response = _call(
        "fangbridge_dbus_bridge",
        "tools/call",
        {
            "name": "dbus_call",
            "arguments": {
                "service": "org.freedesktop.DBus",
                "object_path": "/",
                "interface": "org.freedesktop.DBus",
                "method": "ListNames",
                "bus": "session",
            },
        },
        tmp_path / "dbus-home",
        extra_env={"FANGBRIDGE_OFFLINE_DBUS_STUB": "1"},
    )
    assert _tool_payload(response) == {
        "ok": True,
        "output": 's "stubbed"',
        "bus": "session",
        "service": "org.freedesktop.DBus",
        "method": "ListNames",
    }


def test_sandbox_create_list_destroy_cycle_uses_temporary_home(tmp_path, monkeypatch):
    home = tmp_path / "sandbox-home"
    monkeypatch.syspath_prepend(str(MCP_SERVERS))
    module = _load_server_module(
        "fangbridge_sandbox", "fangbridge_sandbox_lifecycle_test", home, monkeypatch
    )
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    created_response = _direct_tool(
        module, "sandbox_create", {"name": "s6-synthetic"}
    )
    assert created_response.get("jsonrpc") == "2.0" and created_response.get("id") == 17
    created = _tool_payload(created_response)
    sandbox_path = Path(created["path"]).resolve()
    expected_root = (home / ".deepseek" / "data" / "sandboxes").resolve()
    assert created["id"] == "s6-synthetic"
    assert sandbox_path.parent == expected_root
    assert sandbox_path.is_dir()
    active_response = _direct_tool(module, "sandbox_list", {})
    assert active_response.get("jsonrpc") == "2.0" and active_response.get("id") == 17
    active = _tool_payload(active_response)
    assert len(active) == 1
    assert active[0]["id"] == "s6-synthetic" and active[0]["runs"] == 0
    destroyed_response = _direct_tool(
        module, "sandbox_destroy", {"id": "s6-synthetic"}
    )
    assert destroyed_response.get("jsonrpc") == "2.0" and destroyed_response.get("id") == 17
    assert _tool_payload(destroyed_response) == {"destroyed": "s6-synthetic"}
    assert not sandbox_path.exists()
    listed_after_destroy = _direct_tool(module, "sandbox_list", {})
    assert listed_after_destroy.get("jsonrpc") == "2.0" and listed_after_destroy.get("id") == 17
    assert _tool_payload(listed_after_destroy) == []


def test_memory_thin_wrapper_uses_fake_before_module_import(tmp_path, monkeypatch):
    home = tmp_path / "memory-thin-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.syspath_prepend(str(ROOT / "src"))
    core_package = __import__("fangbridge.core", fromlist=["core"])

    class SyntheticMemory:
        async def store(self, content):
            assert content == "synthetic thin memory content"
            return "synthetic-memory-id"

    fake_memory_module = types.ModuleType("fangbridge.core.memory")
    fake_memory_module.get_memory = lambda: SyntheticMemory()
    monkeypatch.setitem(sys.modules, "fangbridge.core.memory", fake_memory_module)
    monkeypatch.setattr(core_package, "memory", fake_memory_module, raising=False)
    module = _load_server_module(
        "fangbridge_memory_thin", "fangbridge_memory_thin_offline_test", home, monkeypatch
    )
    response = module.handle(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {
                "name": "memory_store",
                "arguments": {"content": "synthetic thin memory content"},
            },
        }
    )
    assert response.get("id") == 7
    assert "error" not in response, f"unexpected JSON-RPC error: {response.get('error')}"
    assert _tool_payload(response) == {"stored": "synthetic-memory-id"}


def test_engram_save_uses_local_synthetic_cli_result(tmp_path, monkeypatch):
    module = _load_server_module(
        "fangbridge_engram_bridge", "fangbridge_engram_bridge_offline_test",
        tmp_path / "engram-home", monkeypatch,
    )
    fake_binary = tmp_path / "engram-stub"
    fake_binary.write_text("synthetic fixture only\n", encoding="utf-8")
    monkeypatch.setattr(module, "ENGRAM_BIN", str(fake_binary))
    calls = []

    def synthetic_run(args, **kwargs):
        expected_args = [
            str(fake_binary), "save", "Synthetic title", "Synthetic content",
            "--type", "discovery", "--project", "fangbridge", "--scope", "project",
        ]
        assert args == expected_args
        assert kwargs == {"capture_output": True, "text": True, "timeout": 10}
        calls.append(list(args))
        return subprocess.CompletedProcess(args, 0, stdout="Saved #42\n", stderr="")

    monkeypatch.setattr(module, "subprocess", types.SimpleNamespace(run=synthetic_run))
    response = module.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "engram_save",
                "arguments": {
                    "title": "Synthetic title",
                    "content": "Synthetic content",
                    "type": "discovery",
                },
            },
        }
    )
    assert response.get("id") == 1
    assert "error" not in response, f"unexpected JSON-RPC error: {response.get('error')}"
    assert calls == [[
        str(fake_binary), "save", "Synthetic title", "Synthetic content",
        "--type", "discovery", "--project", "fangbridge", "--scope", "project",
    ]]
    assert _tool_payload(response) == {
        "saved": True,
        "id": "42",
        "title": "Synthetic title",
        "type": "discovery",
        "project": "fangbridge",
        "error": None,
    }


def test_epistemic_check_accepts_synthetic_query(tmp_path):
    response = _call(
        "fangbridge_epistemic",
        "tools/call",
        {"name": "epistemic_check", "arguments": {"query": "Describe deterministic unit tests."}},
        tmp_path / "epistemic-positive",
    )
    assert _tool_payload(response) == {"answerable": True, "reason": "OK"}


def test_security_secrets_scans_synthetic_code(tmp_path):
    response = _call(
        "fangbridge_security_scan",
        "tools/call",
        {
            "name": "security_secrets",
            "arguments": {"code": "password = 'synthetic-only-fixture'"},
        },
        tmp_path / "security-positive",
    )
    payload = _tool_payload(response)
    assert payload["total"] == 1
    assert payload["findings"] == [
        {"type": "password_in_code", "match": "***", "severity": "CRITICAL"}
    ]


def test_doctor_returns_exact_report_with_synthetic_host_probes(tmp_path, monkeypatch):
    rate_limiter = types.ModuleType("fangbridge_rate_limiter")
    rate_limiter.rate_check = lambda _ip: True
    monkeypatch.setitem(sys.modules, "fangbridge_rate_limiter", rate_limiter)
    module = _load_server_module(
        "fangbridge_doctor", "fangbridge_doctor_synthetic", tmp_path / "doctor-home", monkeypatch
    )
    server_path = str(tmp_path / "servers" / "fangbridge_fixture.py")
    module.BASE = str(tmp_path / "servers")
    module.DB_PATH = str(tmp_path / "data" / "memory.db")
    module.LOGS = str(tmp_path / "logs")
    module.SYSTEMD_DIR = str(tmp_path / "systemd")
    module.glob = types.SimpleNamespace(
        glob=lambda pattern: [server_path] if pattern == f"{module.BASE}/fangbridge_*.py" else []
    )
    module.os = types.SimpleNamespace(
        path=types.SimpleNamespace(
            exists=lambda _path: False,
            basename=os.path.basename,
        )
    )
    module.time = types.SimpleNamespace(time=lambda: 1700000000.0)
    statements = []
    db_paths = []

    class SyntheticConnection:
        def execute(self, statement):
            statements.append(statement)

        def close(self):
            pass

    def synthetic_connect(path):
        db_paths.append(path)
        return SyntheticConnection()

    module.sqlite3 = types.SimpleNamespace(connect=synthetic_connect)
    command_results = {
        "df -h / | tail -1 | awk '{print $3\"/\"$2\" (\"$5\")\"}'": "10G/20G (50%)\n",
        "free -h | grep Mem | awk '{print $3\"/\"$2\" (\"$7\" avail)\"}'": "1G/4G (3G avail)\n",
        f"du -sh {module.LOGS} 2>/dev/null": "2M\tlogs\n",
        "ping -c1 -W1 1.1.1.1>/dev/null 2>&1 && echo YES || echo NO": "NO\n",
        "ss -tlnp | grep 4200 | wc -l": "0\n",
    }
    commands = []

    def synthetic_run(command, **_kwargs):
        commands.append(command)
        if isinstance(command, list):
            return types.SimpleNamespace(
                stdout='{"jsonrpc":"2.0","id":1,"result":{"tools":[{"name":"fixture_ping"}]}}',
                stderr="",
                returncode=0,
            )
        return types.SimpleNamespace(
            stdout=command_results[command], stderr="", returncode=0
        )

    module.subprocess = types.SimpleNamespace(run=synthetic_run)
    response = module.handle(
        {"jsonrpc": "2.0", "id": 17, "method": "tools/call", "params": {"name": "doctor", "arguments": {}}}
    )
    assert response.get("jsonrpc") == "2.0" and response.get("id") == 17
    assert _tool_payload(response) == {
        "ts": 1700000000.0,
        "checks": {
            "db_probe": {"status": "ok", "db": module.DB_PATH, "wal": False},
            "mcp_servers": {
                "total": 1,
                "ok": 1,
                "list": {"fangbridge_fixture": {"ok": True, "tools": 1}},
            },
            "systemd": {"units": 0, "list": {}},
            "disk": {"usage": "10G/20G (50%)"},
            "ram": {"usage": "1G/4G (3G avail)"},
            "logs": {"size": "2M"},
            "network": {"online": False},
            "engram": {"installed": False},
            "openfang": {"port_4200": False},
        },
        "summary": "2/9 checks OK",
    }
    assert db_paths == [module.DB_PATH]
    assert statements == ["SELECT 1", "PRAGMA integrity_check"]
    assert commands == [
        ["python3", server_path],
        *command_results,
    ]


def test_ssh_bash_dispatch_uses_synthetic_transport_result(tmp_path, monkeypatch):
    rate_limiter = types.ModuleType("fangbridge_rate_limiter")
    rate_limiter.rate_check = lambda _ip: True
    monkeypatch.setitem(sys.modules, "fangbridge_rate_limiter", rate_limiter)
    module = _load_server_module(
        "fangbridge_ssh_remote", "fangbridge_ssh_remote_synthetic", tmp_path / "ssh-home", monkeypatch
    )
    calls = []

    def synthetic_ssh(command, timeout=30):
        calls.append((command, timeout))
        return "synthetic stdout", "synthetic stderr", 0

    monkeypatch.setattr(module, "ssh", synthetic_ssh)
    response = _direct_tool(
        module, "ssh_bash", {"cmd": "printf synthetic", "timeout": 7}
    )
    assert response.get("jsonrpc") == "2.0" and response.get("id") == 17
    assert calls == [("printf synthetic", 7)]
    assert _tool_payload(response) == {
        "stdout": "synthetic stdout", "stderr": "synthetic stderr", "code": 0
    }


@pytest.mark.parametrize(
    ("server", "expected_tools"),
    [
        ("fangbridge_contract", {"validate_payload", "list_contracts", "validate_command"}),
        ("fangbridge_memory", {"memory_store", "memory_retrieve", "memory_search"}),
        ("fangbridge_policy", {"policy_check"}),
        ("fangbridge_error_boundary", {"error_health"}),
        ("fangbridge_rate_limiter", {"rate_check"}),
    ],
)
def test_tools_list_returns_expected_public_tools(server, expected_tools, tmp_path):
    response = _call(server, "tools/list", {}, tmp_path / server)
    assert "error" not in response, f"{server} returned a JSON-RPC error: {response['error']}"
    result = response["result"]
    assert isinstance(result, dict)
    assert result.get("isError") is not True
    tools = result.get("tools")
    assert isinstance(tools, list)
    names = [tool.get("name") for tool in tools if isinstance(tool, dict)]
    assert len(names) == len(tools), f"{server} returned malformed tool entries: {tools}"
    assert all(isinstance(name, str) for name in names), f"{server} returned unnamed tools: {tools}"
    assert len(names) == len(set(names)), f"{server} returned duplicate tool names: {names}"
    assert expected_tools <= set(names)


def test_contract_validates_synthetic_memory_payload(tmp_path):
    response = _call(
        "fangbridge_contract",
        "tools/call",
        {
            "name": "validate_payload",
            "arguments": {
                "payload_type": "memory_store",
                "data": {"content": "synthetic offline contract fixture"},
            },
        },
        tmp_path / "contract",
    )
    payload = _tool_payload(response)
    assert payload == {"valid": True, "error": "", "type": "memory_store"}


def test_unknown_contract_tool_returns_expected_jsonrpc_error(tmp_path):
    response = _call(
        "fangbridge_contract",
        "tools/call",
        {"name": "definitely_not_a_public_tool", "arguments": {}},
        tmp_path / "contract-error",
    )
    assert response.get("error") == {"code": -32601, "message": "Unknown"}


def test_legacy_reflective_loop_name_returns_exact_unknown_tool_error(tmp_path):
    response = _call(
        "fangbridge_contract",
        "tools/call",
        {"name": "reflective_loop", "arguments": {}},
        tmp_path / "contract-reflective-loop",
    )
    assert response == {
        "jsonrpc": "2.0",
        "id": 1,
        "error": {"code": -32601, "message": "Unknown"},
    }


def test_mcp_generate_returns_valid_synthetic_server_code(tmp_path):
    response = _call(
        "fangbridge_mcp_generator",
        "tools/call",
        {
            "name": "mcp_generate",
            "arguments": {
                "name": "offline_fixture",
                "description": "Synthetic offline fixture",
                "tools": [
                    {
                        "name": "fixture_ping",
                        "description": "Return a synthetic result",
                        "parameters": {"value": {"type": "string"}},
                    }
                ],
            },
        },
        tmp_path / "mcp-generate",
        stub_external=True,
    )
    payload = _tool_payload(response)
    code = payload.get("code")
    assert isinstance(code, str)
    compile(code, "<synthetic-mcp-server>", "exec")
    assert '"name":"fixture_ping"' in code
    assert "Synthetic offline fixture" in code


def test_memory_store_and_retrieve_use_only_temporary_home(tmp_path):
    home = tmp_path / "memory-home"
    stored = _call(
        "fangbridge_memory",
        "tools/call",
        {"name": "memory_store", "arguments": {"content": "synthetic offline memory fixture"}},
        home,
    )
    stored_payload = _tool_payload(stored)
    assert stored_payload.get("stored") is True
    memory_id = stored_payload.get("id")
    assert isinstance(memory_id, str) and memory_id

    retrieved = _call(
        "fangbridge_memory",
        "tools/call",
        {"name": "memory_retrieve", "arguments": {"memory_id": memory_id}},
        home,
    )
    retrieved_payload = _tool_payload(retrieved)
    assert retrieved_payload["id"] == memory_id
    assert retrieved_payload["content"] == "synthetic offline memory fixture"
