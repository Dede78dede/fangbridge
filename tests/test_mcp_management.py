"""Offline MCP configuration and protocol checks against public checkout files."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PUBLIC_MCP_EXAMPLE = REPOSITORY_ROOT / "config" / "examples" / "mcp.json"
PUBLIC_CATALOG = REPOSITORY_ROOT / "config" / "examples" / "mcp-catalog.json"
PUBLIC_PROFILES = REPOSITORY_ROOT / "config" / "examples" / "mcp-profiles"
EXPECTED_PUBLIC_SERVERS = {"Engram", "codebase-memory", "fangbridge-contract"}
PUBLIC_STDIO_SERVERS = ("fangbridge_contract", "fangbridge_memory", "fangbridge_policy")
EXPECTED_TOOLS = {
    "fangbridge_contract": {"validate_payload", "list_contracts", "validate_command"},
    "fangbridge_memory": {
        "memory_store", "memory_retrieve", "memory_search", "memory_delete",
        "memory_stats", "memory_consolidate", "memory_rate_stats",
        "memory_dedup", "memory_decay", "memory_persist", "memory_linked",
    },
    "fangbridge_policy": {"policy_check", "policy_reload"},
}
EXPECTED_CATALOG_STATUS_COUNTS = {
    "active": 78,
    "deprecated": 3,
    "excluded": 31,
    "experimental": 9,
}

_OFFLINE_SITE = r'''
import os
import socket
import subprocess
import urllib.request

def _blocked(*args, **kwargs):
    log = os.environ.get("FANGBRIDGE_OFFLINE_GUARD_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write("blocked external/process call\\n")
    raise RuntimeError("network, listeners, and nested processes are blocked")

socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.socket.connect = _blocked
socket.socket.connect_ex = _blocked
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
    import http.client
    http.client.HTTPConnection.connect = _blocked
except Exception:
    pass
'''


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _tools_list(server: str, home: Path) -> tuple[dict, float]:
    home.mkdir(parents=True, exist_ok=True)
    bootstrap = home / "bootstrap"
    bootstrap.mkdir()
    (bootstrap / "sitecustomize.py").write_text(_OFFLINE_SITE, encoding="utf-8")
    env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL") if key in os.environ}
    env.update({
        "HOME": str(home),
        "PYTHONDONTWRITEBYTECODE": "1",
        "FANGBRIDGE_OFFLINE_GUARD_LOG": str(home / "offline-guard.log"),
    })
    env["PYTHONPATH"] = os.pathsep.join(
        (str(bootstrap), str(REPOSITORY_ROOT / "src"), str(REPOSITORY_ROOT / "mcp-servers"))
    )
    request = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}) + "\n"
    started = time.monotonic()
    completed = subprocess.run(
        [sys.executable, str(REPOSITORY_ROOT / "mcp-servers" / f"{server}.py")],
        input=request, text=True, capture_output=True, timeout=3,
        cwd=REPOSITORY_ROOT, env=env,
    )
    guard_log = home / "offline-guard.log"
    assert not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
        f"{server} attempted an external/process side effect"
    )
    elapsed = time.monotonic() - started
    assert completed.returncode == 0, f"{server}: {completed.stderr[-300:]}"
    responses = []
    for line in completed.stdout.splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict) and item.get("id") == 1:
            responses.append(item)
    assert len(responses) == 1, f"{server}: expected exactly one JSON-RPC response"
    response = responses[0]
    assert set(response) == {"jsonrpc", "id", "result"}, f"{server}: unexpected response envelope"
    assert response["jsonrpc"] == "2.0" and response["id"] == 1
    result = response["result"]
    assert isinstance(result, dict) and set(result) == {"tools"}, f"{server}: malformed tools/list result"
    tools = result["tools"]
    assert isinstance(tools, list) and tools, f"{server}: tools/list returned no tools"
    assert all(
        isinstance(tool, dict)
        and set(tool) == {"name", "description", "inputSchema"}
        and isinstance(tool["name"], str)
        and isinstance(tool["description"], str)
        and isinstance(tool["inputSchema"], dict)
        and tool["inputSchema"].get("type") == "object"
        for tool in tools
    ), f"{server}: tool definition does not match the public JSON Schema envelope"
    assert {tool["name"] for tool in tools} == EXPECTED_TOOLS[server], (
        f"{server}: public tool set changed"
    )
    return result, elapsed


def test_public_mcp_example_is_exact_core_lite_profile() -> None:
    config = _read_json(PUBLIC_MCP_EXAMPLE)
    core_lite = _read_json(PUBLIC_PROFILES / "core-lite.json")
    assert config == core_lite
    assert set(config) == {"servers"}
    assert set(config["servers"]) == EXPECTED_PUBLIC_SERVERS
    assert all(value == {} for value in config["servers"].values())


def test_public_catalog_has_versioned_schema_and_status_counts() -> None:
    catalog = _read_json(PUBLIC_CATALOG)
    assert set(catalog) == {"servers"}
    servers = catalog["servers"]
    assert isinstance(servers, dict) and len(servers) == 121
    assert all(
        isinstance(name, str)
        and isinstance(entry, dict)
        and set(entry) == {"_status", "disabled", "enabled"}
        and isinstance(entry["disabled"], bool)
        and isinstance(entry["enabled"], bool)
        and entry["enabled"] is (not entry["disabled"])
        for name, entry in servers.items()
    ), "public catalog entry schema or enabled/disabled configuration is invalid"
    status_counts: dict[str, int] = {}
    for entry in servers.values():
        status = entry["_status"]
        assert status in {"active", "deprecated", "excluded", "experimental"}
        status_counts[status] = status_counts.get(status, 0) + 1
    assert status_counts == EXPECTED_CATALOG_STATUS_COUNTS


def test_public_profiles_reference_known_catalog_servers_or_core_aliases() -> None:
    catalog_names = set(_read_json(PUBLIC_CATALOG)["servers"])
    core_aliases = EXPECTED_PUBLIC_SERVERS | {
        "fangbridge-meta-router", "llm-gateway", "sys-core", "codebase-memory-subset",
        "context7",
    }
    for profile_path in sorted(PUBLIC_PROFILES.glob("*.json")):
        profile = _read_json(profile_path)
        assert set(profile) == {"servers"}, f"{profile_path.name}: invalid profile envelope"
        assert isinstance(profile["servers"], dict)
        assert all(value == {} for value in profile["servers"].values())
        unknown = set(profile["servers"]) - catalog_names - core_aliases
        assert not unknown, f"{profile_path.name}: unresolved public server references {sorted(unknown)}"


def test_public_checkout_stdio_servers_list_tools_under_isolated_home(tmp_path: Path) -> None:
    for server in PUBLIC_STDIO_SERVERS:
        source = REPOSITORY_ROOT / "mcp-servers" / f"{server}.py"
        assert source.is_file(), f"missing public checkout source: {source}"
        result, elapsed = _tools_list(server, tmp_path / server)
        assert elapsed < 3, f"{server}: tools/list exceeded the 3-second limit"
        assert result["tools"]


def test_historical_deployment_catalog_has_active_count_and_disabled_explanations() -> None:
    pytest.skip(
        "NOT VERIFIABLE in sanitized public checkout: the historical count and disabled-server "
        "explanations came from an installed machine catalog that is not versioned here. Owner: "
        "repository maintainer. Remedy: publish a sanitized, versioned catalog fixture with the "
        "disabled-server explanations."
    )


def test_historical_deployment_launch_arguments_are_not_versioned() -> None:
    pytest.skip(
        "NOT VERIFIABLE in sanitized public checkout: the versioned examples and profiles contain "
        "server names with empty configuration objects, not installed launch arguments, environment, "
        "or working directories. Owner: Andrea / deployment configuration maintainer. Remedy: publish "
        "a sanitized, versioned deployment fixture with exact launch configuration, then assert its "
        "commands and required fields without reading an installed host catalog."
    )
