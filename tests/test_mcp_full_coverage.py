"""Offline JSON-RPC tools/list contracts for the historical public MCP source set.

All child processes receive an isolated HOME and a sitecustomize guard that
blocks outbound connections, socket listeners, and nested process launches.
Persistent WebSocket/TUI listeners are intentionally excluded from stdio tests.
"""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
MCP_SERVERS = ROOT / "mcp-servers"

# This is the public MCP source set previously exercised by the repository's
# import/tools-list smoke, plus each enabled public-catalog source with a stdio
# MCP entrypoint. Non-server modules are not included just because they mention
# tools/list in source text.
MCP_STDIO_SERVERS = (
    "fangbridge_a2a", "fangbridge_audit", "fangbridge_auth",
    "fangbridge_balance_manager", "fangbridge_chrome_manager",
    "fangbridge_circuit_breaker", "fangbridge_cli_orchestrator",
    "fangbridge_code", "fangbridge_code_agent", "fangbridge_code_quality",
    "fangbridge_consciousness", "fangbridge_contract", "fangbridge_cross",
    "fangbridge_cross_level", "fangbridge_db",
    "fangbridge_dbus_bridge", "fangbridge_diag", "fangbridge_distillation",
    "fangbridge_doctor", "fangbridge_edge_mode", "fangbridge_embed_onnx",
    "fangbridge_embed_wasm", "fangbridge_engram_bridge", "fangbridge_epistemic",
    "fangbridge_error_boundary", "fangbridge_evo", "fangbridge_fireforget",
    "fangbridge_hands", "fangbridge_hotreload", "fangbridge_logging",
    "fangbridge_mcp_base", "fangbridge_mcp_generator", "fangbridge_memory",
    "fangbridge_memory_thin", "fangbridge_mixture", "fangbridge_openfang_bridge",
    "fangbridge_optimizer", "fangbridge_orchestrator",
    "fangbridge_orchestrator_manager", "fangbridge_os", "fangbridge_planner",
    "fangbridge_policy", "fangbridge_pr_automation", "fangbridge_predictive",
    "fangbridge_prompt_optimizer", "fangbridge_rate_limiter", "fangbridge_roma",
    "fangbridge_router_thin", "fangbridge_sandbox", "fangbridge_security_scan",
    "fangbridge_semantic_router", "fangbridge_sentinel", "fangbridge_sequential",
    "fangbridge_session", "fangbridge_snapshot", "fangbridge_ssh_remote",
    "fangbridge_systemops", "fangbridge_telegram_gateway",
    "fangbridge_unified", "fangbridge_unified_search", "fangbridge_wikillm",
    "fangbridge_writer", "fangbridge_context_offloader", "fangbridge_credentials",
    "fangbridge_enhancements", "fangbridge_it_en_dict", "fangbridge_ollama_functions",
    "fangbridge_skill_connector", "fangbridge_stitch",
)
PERSISTENT_LISTENERS = (
    "fangbridge_dashboard", "fangbridge_tui_bridge",
    "fangbridge_tui_live", "fangbridge_websocket",
)
PUBLIC_CATALOG_SOURCE_ALIASES = {"fangbridge-prompt-opt": "fangbridge_prompt_optimizer"}
KNOWN_NON_STDIO_PUBLIC_CATALOG_SOURCES = {
    "fangbridge_autonomy",
    "fangbridge_geocoding",
    "fangbridge_ponytail",
    "fangbridge_prompt_pruner",
    "fangbridge_tokenflux",
    "fangbridge_zero_cost",
}


def _is_stdio_mcp_source(source: Path) -> bool:
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    functions = {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    string_literals = {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    dispatchers = {"handle", "handle_request"}
    calls_legacy_loop_with_dispatcher = any(
        isinstance(node, ast.Call)
        and (
            isinstance(node.func, ast.Name) and node.func.id == "run_legacy_loop"
            or isinstance(node.func, ast.Attribute) and node.func.attr == "run_legacy_loop"
        )
        and any(
            isinstance(arg, ast.Name) and arg.id in dispatchers
            for arg in node.args
        )
        for node in ast.walk(tree)
    )
    return bool(functions & dispatchers) and "tools/list" in string_literals and calls_legacy_loop_with_dispatcher


def test_enabled_public_catalog_stdio_sources_are_classified() -> None:
    catalog = json.loads(
        (ROOT / "config" / "examples" / "mcp-catalog.json").read_text(encoding="utf-8")
    )["servers"]
    enabled_stdio = set()
    enabled_non_stdio = set()
    for name, metadata in catalog.items():
        if not name.startswith("fangbridge-") or metadata.get("enabled") is not True:
            continue
        stem = PUBLIC_CATALOG_SOURCE_ALIASES.get(name, name.replace("-", "_"))
        source = MCP_SERVERS / f"{stem}.py"
        assert source.is_file(), f"enabled public catalog entry has no source: {name} -> {source.name}"
        if _is_stdio_mcp_source(source):
            enabled_stdio.add(stem)
        else:
            enabled_non_stdio.add(stem)
    assert enabled_non_stdio == KNOWN_NON_STDIO_PUBLIC_CATALOG_SOURCES, {
        "enabled_public_catalog_sources_need_explicit_stdio_classification": sorted(
            enabled_non_stdio ^ KNOWN_NON_STDIO_PUBLIC_CATALOG_SOURCES
        )
    }
    assert enabled_stdio <= set(MCP_STDIO_SERVERS), {
        "enabled_stdio_servers_missing_from_matrix": sorted(enabled_stdio - set(MCP_STDIO_SERVERS))
    }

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
    raise RuntimeError("network, listener, and child-process operations are blocked in this test")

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
class _SyntheticHTTPResponse:
    def __init__(self, payload):
        self.payload = payload
    def __enter__(self):
        return self
    def __exit__(self, *_args):
        return False
    def read(self):
        return self.payload

def _offline_urlopen(url, *args, **kwargs):
    target = getattr(url, "full_url", url)
    if (
        os.environ.get("FANGBRIDGE_OFFLINE_OPENFANG_STUB") == "1"
        and target == "http://127.0.0.1:50051/mcp"
    ):
        return _SyntheticHTTPResponse(
            b'{"jsonrpc":"2.0","id":1,"result":{"tools":[{"name":"synthetic_openfang_probe"}]}}'
        )
    return _blocked(url, *args, **kwargs)

urllib.request.urlopen = _offline_urlopen
urllib.request.urlretrieve = _blocked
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
'''


@pytest.mark.parametrize(
    "server",
    [
        *MCP_STDIO_SERVERS,
        *[
            pytest.param(
                server,
                marks=pytest.mark.skip(
                    reason=(
                        "listener persistente, non MCP stdio; Owner: Andrea; remedy: "
                        "verificare solo in un gate deployment dedicato e approvato"
                    )
                ),
            )
            for server in PERSISTENT_LISTENERS
        ],
    ],
)
def test_tools_list_returns_one_success_envelope_offline(server: str, tmp_path: Path) -> None:
    script = MCP_SERVERS / f"{server}.py"
    assert script.is_file(), f"missing public MCP source: {script.name}"
    home = tmp_path / "home"
    home.mkdir()
    bootstrap = tmp_path / "bootstrap"
    bootstrap.mkdir()
    (bootstrap / "sitecustomize.py").write_text(_OFFLINE_SITE, encoding="utf-8")
    env = {
        "PATH": os.defpath,
        "HOME": str(home),
        "FANGBRIDGE_OFFLINE_GUARD_LOG": str(home / "offline-guard.log"),
        "PYTHONPATH": os.pathsep.join((str(bootstrap), str(ROOT / "src"), str(MCP_SERVERS))),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
    }
    if server == "fangbridge_wikillm":
        env["FB_WIKI_DIR"] = str(home / ".deepseek" / "wiki")
        env["FANGBRIDGE_OFFLINE_WIKI_GIT_STUB"] = "1"
    if server == "fangbridge_openfang_bridge":
        env["FANGBRIDGE_OFFLINE_OPENFANG_STUB"] = "1"
    if server == "fangbridge_balance_manager":
        env["FANGBRIDGE_OFFLINE_BALANCE_STUB"] = "1"
    if server == "fangbridge_predictive":
        env["FANGBRIDGE_OFFLINE_PREDICTIVE_STUB"] = "1"
    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    process = subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(request) + "\n",
        capture_output=True,
        text=True,
        timeout=15,
        cwd=ROOT,
        env=env,
    )
    guard_log = home / "offline-guard.log"
    assert not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
        f"{server} attempted an external/process side effect: "
        f"{guard_log.read_text(encoding='utf-8') if guard_log.exists() else ''}"
    )
    assert process.returncode == 0, f"{server}: {process.stderr[-800:]}"
    responses = []
    for line in process.stdout.splitlines():
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and candidate.get("id") == 1:
            responses.append(candidate)
    assert len(responses) == 1, f"{server} emitted {len(responses)} JSON-RPC responses for id 1"
    response = responses[0]
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == 1
    assert ("result" in response) != ("error" in response)
    assert "result" in response, f"{server} returned a JSON-RPC error: {response.get('error')}"
    result = response["result"]
    assert isinstance(result, dict)
    assert result.get("isError") is not True
    tools = result.get("tools")
    assert isinstance(tools, list) and tools, f"{server} returned no tools"
    assert all(isinstance(tool, dict) and isinstance(tool.get("name"), str) for tool in tools)
    names = [tool["name"] for tool in tools]
    assert len(names) == len(set(names)), f"{server} returned duplicate tool names: {names}"


def test_public_mcp_server_sources_compile_without_execution() -> None:
    sources = sorted(MCP_SERVERS.glob("fangbridge_*.py"))
    assert sources, "no public FangBridge MCP server sources found"
    for source in sources:
        compile(source.read_text(encoding="utf-8"), str(source), "exec")
