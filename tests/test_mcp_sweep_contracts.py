"""Deterministic offline contracts for the legacy MCP sweep inventory."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import types
import urllib.request

import pytest

ROOT = Path(__file__).resolve().parents[1]
MCP_SERVERS = ROOT / "mcp-servers"


@pytest.fixture(autouse=True)
def _block_external_and_process_side_effects(monkeypatch):
    blocked_calls = []

    def blocked(name):
        def _call(*_args, **_kwargs):
            blocked_calls.append(name)
            raise RuntimeError(f"{name} blocked by offline MCP contract")
        return _call

    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    for name in ("create_connection", "getaddrinfo", "gethostbyname", "gethostbyaddr"):
        if hasattr(socket, name):
            monkeypatch.setattr(socket, name, blocked(f"socket.{name}"))
    monkeypatch.setattr(socket.socket, "connect", blocked("socket.connect"))
    monkeypatch.setattr(socket.socket, "connect_ex", blocked("socket.connect_ex"))

    try:
        import requests
        monkeypatch.setattr(requests.sessions.Session, "request", blocked("requests.request"))
    except Exception:
        pass
    try:
        import httpx
        monkeypatch.setattr(httpx.Client, "send", blocked("httpx.Client.send"))
        monkeypatch.setattr(httpx.AsyncClient, "send", blocked("httpx.AsyncClient.send"))
    except Exception:
        pass

    for name in ("bind", "listen", "accept", "send", "sendall", "sendto"):
        if hasattr(socket.socket, name):
            monkeypatch.setattr(socket.socket, name, blocked(f"socket.{name}"))
    monkeypatch.setattr(urllib.request, "urlopen", blocked("urllib.request.urlopen"))
    monkeypatch.setattr(urllib.request, "urlretrieve", blocked("urllib.request.urlretrieve"))
    for name in ("run", "Popen", "call", "check_call", "check_output"):
        if hasattr(subprocess, name):
            monkeypatch.setattr(subprocess, name, blocked(f"subprocess.{name}"))
    for name in ("system", "popen", "fork", "forkpty", "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe", "posix_spawn", "posix_spawnp"):
        if hasattr(os, name):
            monkeypatch.setattr(os, name, blocked(f"os.{name}"))
    try:
        import http.client
        monkeypatch.setattr(http.client.HTTPConnection, "connect", blocked("http.client.connect"))
    except Exception:
        pass

    yield
    assert not blocked_calls, f"unexpected external/process calls: {blocked_calls}"


def _load(server: str, module_name: str, home: Path, monkeypatch):
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.syspath_prepend(str(ROOT / "src"))
    spec = importlib.util.spec_from_file_location(module_name, MCP_SERVERS / f"{server}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _call(module, tool: str, arguments: dict) -> dict:
    return module.handle(
        {
            "jsonrpc": "2.0",
            "id": 17,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        }
    )


def _payload(response: dict) -> dict:
    assert response.get("jsonrpc") == "2.0" and response.get("id") == 17
    assert "error" not in response, f"unexpected JSON-RPC error: {response}"
    result = response.get("result")
    assert isinstance(result, dict) and result.get("isError") is not True
    content = result.get("content")
    assert content and isinstance(content[0].get("text"), str)
    return json.loads(content[0]["text"])


def test_balance_force_uses_inert_monitor_and_exact_payload(tmp_path, monkeypatch):
    import threading

    class InertThread:
        def __init__(self, *args, **kwargs):
            self.started = False

        def start(self):
            self.started = True

    monkeypatch.setattr(threading, "Thread", InertThread)
    module = _load("fangbridge_balance_manager", "sweep_balance_force", tmp_path / "home", monkeypatch)
    module.current_state = "NORMAL"
    monkeypatch.setattr(module, "free_ram", lambda: 2048)
    monkeypatch.setattr(
        module, "subprocess", types.SimpleNamespace(run=lambda *a, **k: pytest.fail("unexpected process call"))
    )
    assert _payload(_call(module, "balance_force", {"state": "BALANCED"})) == {
        "state": "BALANCED",
        "ram_mb": 2048,
        "config": {"pool_max": 5, "ensemble": 2, "chrome": "free"},
    }


@pytest.mark.parametrize(
    ("tool", "arguments", "expected"),
    [
        ("chrome_stop", {}, {"action": "stop", "result": "already_dead"}),
        ("chrome_restore", {}, {"action": "restore", "result": "not_running", "signalled": 0}),
        (
            "chrome_kill",
            {"save_tabs": False},
            {
                "action": "kill",
                "result": "not_running",
                "signalled": 0,
                "tabs_saved": False,
                "tabs_note": "memory scrape removed; use restore-last-session",
            },
        ),
        ("chrome_auto", {}, {"decision": "keep", "ram_mb": 1000, "chrome": "dead"}),
    ],
    ids=["stop-empty", "restore-empty", "kill-empty", "auto-keep"],
)
def test_chrome_lifecycle_uses_synthetic_empty_inventory(tool, arguments, expected, tmp_path, monkeypatch):
    module = _load("fangbridge_chrome_manager", f"sweep_{tool}", tmp_path / tool, monkeypatch)
    monkeypatch.setattr(module, "_chrome_processes", lambda: [])
    monkeypatch.setattr(module, "_mem_available_mb", lambda: 1000)
    assert _payload(_call(module, tool, arguments)) == expected


def test_cli_invoke_returns_exact_unknown_tool_payload_without_subprocess(tmp_path, monkeypatch):
    module = _load("fangbridge_cli_orchestrator", "sweep_cli_invoke", tmp_path / "cli", monkeypatch)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    monkeypatch.setattr(
        module, "subprocess", types.SimpleNamespace(run=lambda *a, **k: pytest.fail("unknown CLI must not spawn"))
    )
    assert _payload(
        _call(module, "cli_invoke", {"tool": "unknown_synthetic_tool", "prompt": "synthetic prompt"})
    ) == {"ok": False, "error": "Unknown tool: unknown_synthetic_tool"}


def test_consciousness_start_uses_stubbed_service_and_inert_thread(tmp_path, monkeypatch):
    module = _load("fangbridge_consciousness", "sweep_consciousness_start", tmp_path / "consciousness", monkeypatch)
    starts = []

    class StubConsciousness:
        running = False
        thought_interval = 30

        def run(self):
            pytest.fail("consciousness run loop must not start")

    class InertThread:
        def __init__(self, target, daemon=False):
            self.target, self.daemon = target, daemon

        def start(self):
            starts.append((self.target, self.daemon))

    monkeypatch.setattr(module, "Consciousness", StubConsciousness)
    monkeypatch.setattr(module.threading, "Thread", InertThread)
    module.consciousness = None
    assert _payload(_call(module, "consciousness_start", {})) == {
        "started": True, "provider": "phi4", "interval_s": 30
    }
    assert len(starts) == 1 and starts[0][1] is True


@pytest.mark.parametrize(
    ("tool", "expected"),
    [
        ("consciousness_stop", {"not_running": True}),
        ("consciousness_status", {"awake": False, "message": "Consciousness not started"}),
    ],
)
def test_consciousness_inactive_branches_are_exact(tool, expected, tmp_path, monkeypatch):
    module = _load("fangbridge_consciousness", f"sweep_{tool}", tmp_path / tool, monkeypatch)
    module.consciousness = None
    assert _payload(_call(module, tool, {})) == expected


def test_consciousness_pulse_is_an_exact_rpc_error_not_success(tmp_path, monkeypatch):
    module = _load("fangbridge_consciousness", "sweep_consciousness_pulse", tmp_path / "pulse", monkeypatch)
    module.consciousness = None
    assert _call(module, "consciousness_pulse", {}) == {
        "jsonrpc": "2.0", "id": 17,
        "error": {"code": -32000, "message": "Consciousness not running"},
    }


def test_dbus_event_uses_fixed_clock_and_fast_path(tmp_path, monkeypatch):
    module = _load("fangbridge_dbus_bridge", "sweep_dbus_event", tmp_path / "dbus", monkeypatch)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    monkeypatch.setattr(module.time, "time", lambda: 1700000000.0)
    monkeypatch.setattr(module, "slow_path", lambda *a, **k: pytest.fail("fast path expected"), raising=False)
    assert _payload(
        _call(
            module,
            "dbus_event",
            {
                "interface": "org.freedesktop.Notifications",
                "member": "NotificationClosed",
                "body": "synthetic",
            },
        )
    ) == {
        "interface": "org.freedesktop.Notifications",
        "member": "NotificationClosed",
        "body": "synthetic",
        "sender": "",
        "ts": 1700000000.0,
        "router": {"routed": "fast", "action": "ignored"},
    }


def test_fangbridge_diag_dispatch_uses_synthetic_probe_result(tmp_path, monkeypatch):
    module = _load("fangbridge_diag", "sweep_fangbridge_diag", tmp_path / "diag", monkeypatch)
    calls = []
    fixtures = {
        "net_diag": {"connectivity": "ONLINE", "interfaces": "synthetic0"},
        "sys_diag": {"ram": "synthetic-ram", "cpu": "synthetic-load"},
        "service_diag": {"openfang": "active"},
        "config_diag": {"mcp_servers": "1", "deepseek_config": "0"},
    }

    def synthetic_probe(name):
        def probe():
            calls.append(name)
            return fixtures[name]
        return probe

    for name in fixtures:
        monkeypatch.setattr(module, name, synthetic_probe(name))
    monkeypatch.setattr(module, "_ram_pressure", lambda: False)
    monkeypatch.setattr(module.time, "strftime", lambda _format: "synthetic-time")
    expected = {
        "timestamp": "synthetic-time",
        "network": fixtures["net_diag"],
        "system": fixtures["sys_diag"],
        "services": fixtures["service_diag"],
        "config": fixtures["config_diag"],
        "suggestions": [],
    }
    response = module.handle({
        "jsonrpc": "2.0",
        "id": 17,
        "method": "tools/call",
        "params": {"name": "fangbridge_diag", "arguments": {}},
    })
    assert response == {
        "jsonrpc": "2.0",
        "id": 17,
        "result": {"content": [{"type": "text", "text": json.dumps(expected, indent=2)}]},
    }
    assert calls == ["net_diag", "sys_diag", "service_diag", "config_diag"]


def test_edge_apply_returns_exact_standard_profile_with_stubbed_ram(tmp_path, monkeypatch):
    module = _load("fangbridge_edge_mode", "sweep_edge_apply", tmp_path / "edge", monkeypatch)
    monkeypatch.setattr(module, "free_ram_mb", lambda: 2048)
    assert _payload(_call(module, "edge_apply", {"profile": "standard"})) == {
        "profile": "standard",
        "description": "Laptop / VPS — balanced performance",
        "ram_mb": 2048,
        "actions": ["Ensemble size: 2", "Providers: gemini, nvidia, groq", "Max servers: 15"],
        "features": ["memory", "gateway", "error_boundary", "rate_limiter", "hands_full", "code_agent", "sentinel", "predictive"],
    }


@pytest.mark.parametrize("tool", ["engram_to_memory", "engram_bidirectional"])
def test_engram_legacy_names_are_exact_rpc_errors_in_core_slim(tool, tmp_path, monkeypatch):
    monkeypatch.delenv("FANG_ENGRAM_BRIDGE_FULL", raising=False)
    module = _load("fangbridge_engram_bridge", f"sweep_{tool}_slim", tmp_path / tool, monkeypatch)
    assert _call(module, tool, {}) == {
        "jsonrpc": "2.0", "id": 17,
        "error": {"code": -32601, "message": "legacy tool disabled in core slim"},
    }


@pytest.mark.parametrize("tool", ["engram_to_memory", "engram_bidirectional"])
def test_engram_legacy_names_are_exact_rpc_errors_when_full_mode_advertises_them(tool, tmp_path, monkeypatch):
    monkeypatch.setenv("FANG_ENGRAM_BRIDGE_FULL", "1")
    module = _load("fangbridge_engram_bridge", f"sweep_{tool}_full", tmp_path / f"{tool}-full", monkeypatch)
    assert _call(module, tool, {}) == {
        "jsonrpc": "2.0", "id": 17,
        "error": {"code": -32601, "message": "Not found"},
    }


def test_engram_sync_uses_synthetic_helpers_in_full_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("FANG_ENGRAM_BRIDGE_FULL", "1")
    module = _load("fangbridge_engram_bridge", "sweep_engram_sync", tmp_path / "engram-sync", monkeypatch)
    monkeypatch.setattr(module, "sync_e2m", lambda: {"synced": 2, "engram_total": 2})
    monkeypatch.setattr(module, "sync_m2e", lambda: {"total": 3, "hip": 1, "neo": 2, "synced": True})
    assert _payload(_call(module, "engram_sync", {})) == {
        "engram_to_memory": {"synced": 2, "engram_total": 2},
        "memory_to_engram": {"total": 3, "hip": 1, "neo": 2, "synced": True},
    }


def test_error_can_proceed_uses_synthetic_pressure_result(tmp_path, monkeypatch):
    module = _load("fangbridge_error_boundary", "sweep_error_can_proceed", tmp_path / "error", monkeypatch)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    monkeypatch.setattr(module, "can_proceed", lambda: (False, "synthetic pressure"))
    assert _payload(_call(module, "error_can_proceed", {})) == {
        "can_proceed": False, "reason": "synthetic pressure", "action": "call error_emergency"
    }


def test_error_emergency_stubs_cleanup_and_post_cleanup_metrics(tmp_path, monkeypatch):
    module = _load("fangbridge_error_boundary", "sweep_error_emergency", tmp_path / "emergency", monkeypatch)
    calls = []
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    monkeypatch.setattr(module, "emergency", lambda: calls.append("emergency"))
    monkeypatch.setattr(module, "can_proceed", lambda: (True, "synthetic-ready"))
    monkeypatch.setattr(module, "log", lambda *a, **k: None)
    assert _payload(_call(module, "error_emergency", {})) == {
        "cleanup_done": True, "can_proceed": True, "reason": "synthetic-ready"
    }
    assert calls == ["emergency"]


def test_hands_llm_gateway_call_uses_local_identity_route(tmp_path, monkeypatch):
    module = _load("fangbridge_hands", "sweep_hands_identity", tmp_path / "hands", monkeypatch)
    monkeypatch.setattr(module, "is_online", lambda: pytest.fail("identity route must not probe network"), raising=False)
    monkeypatch.setattr(module, "gateway_call", lambda *a, **k: pytest.fail("identity route must not call provider"), raising=False)
    assert _payload(_call(module, "llm_gateway_call", {"prompt": "chi sei"})) == {
        "text": "FangBridge v4.9 | Gateway v10 Streaming | 9 LLM | 26 rules",
        "routed": True, "provider": "local-router", "streaming": False,
    }


def test_optimizer_budget_predict_uses_synthetic_gemini_quota(tmp_path, monkeypatch):
    module = _load("fangbridge_optimizer", "sweep_optimizer_budget", tmp_path / "optimizer-budget", monkeypatch)
    observed = []
    monkeypatch.setattr(
        module,
        "predictive_budget",
        types.SimpleNamespace(predict_exhaustion=lambda provider: observed.append(provider) or {"status": "ok", "remaining": 500}),
    )
    assert _payload(_call(module, "optimizer_budget_predict", {"provider": "gemini"})) == {
        "status": "ok", "remaining": 500
    }
    assert observed == ["gemini"]


def test_optimizer_context_inject_stubs_memory_search(tmp_path, monkeypatch):
    module = _load("fangbridge_optimizer", "sweep_optimizer_context", tmp_path / "optimizer-context", monkeypatch)
    calls = []

    def synthetic_run(args, **kwargs):
        calls.append((args, kwargs))
        return types.SimpleNamespace(
            stdout=json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": "[]"}]}}),
            stderr="", returncode=0,
        )

    monkeypatch.setattr(module, "subprocess", types.SimpleNamespace(run=synthetic_run))
    assert _payload(_call(module, "optimizer_context_inject", {"prompt": "synthetic query"})) == {
        "enriched": "synthetic query", "original_len": 15, "enriched_len": 15
    }
    assert len(calls) == 1
    sent = json.loads(calls[0][1]["input"].strip())
    assert sent["params"] == {"name": "memory_search", "arguments": {"query": "synthetic query", "top_k": 3}}


def test_orchestrate_uses_empty_task_fixture_and_frozen_clock(tmp_path, monkeypatch):
    module = _load("fangbridge_orchestrator", "sweep_orchestrate", tmp_path / "orchestrator", monkeypatch)
    module.PRIORITY_TASKS = []
    module.datetime = types.SimpleNamespace(now=lambda: types.SimpleNamespace(hour=10))
    module.time = types.SimpleNamespace(monotonic=lambda: 100.0, time=lambda: 1700000000.0)
    assert _payload(_call(module, "orchestrate", {})) == {
        "ts": 1700000000.0, "hour": 10, "status": "completed", "mode": "daytime",
        "tasks_completed": 0, "results": {}, "elapsed_s": 0, "token_cost": 0,
    }


def test_orchestrate_status_is_exact_unknown_rpc_error(tmp_path, monkeypatch):
    module = _load("fangbridge_orchestrator", "sweep_orchestrate_status", tmp_path / "orchestrator-status", monkeypatch)
    assert _call(module, "orchestrate_status", {}) == {
        "jsonrpc": "2.0", "id": 17, "error": {"code": -32601, "message": "Unknown"}
    }


def test_os_backup_trigger_returns_exact_absent_script_result(tmp_path, monkeypatch):
    module = _load("fangbridge_os", "sweep_os_backup", tmp_path / "os-backup", monkeypatch)
    assert _payload(_call(module, "os_backup_trigger", {})) == {
        "triggered": False, "result": "backup script not found"
    }


def test_os_notify_stubs_desktop_process(tmp_path, monkeypatch):
    module = _load("fangbridge_os", "sweep_os_notify", tmp_path / "os-notify", monkeypatch)
    calls = []

    def synthetic_run(args, **kwargs):
        calls.append(args)
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(module, "subprocess", types.SimpleNamespace(run=synthetic_run))
    assert _payload(_call(module, "os_notify", {"title": "synthetic title", "body": "synthetic body"})) == {"sent": True}
    assert calls == [["notify-send", "-i", "dialog-information", "-u", "normal", "--", "synthetic title", "synthetic body"]]


def test_planner_plan_uses_synthetic_gateway_response(tmp_path, monkeypatch):
    module = _load("fangbridge_planner", "sweep_planner_plan", tmp_path / "planner", monkeypatch)
    calls = []
    gateway_text = json.dumps({"text": json.dumps({"plan": []})})
    child = {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": gateway_text}]}}

    def synthetic_run(args, **kwargs):
        calls.append((args, kwargs))
        return types.SimpleNamespace(stdout=json.dumps(child), returncode=0)

    monkeypatch.setattr(module, "subprocess", types.SimpleNamespace(run=synthetic_run))
    assert _payload(_call(module, "planner_plan", {"goal": "synthetic offline planning goal"})) == {"plan": []}
    assert len(calls) == 1
    request = json.loads(calls[0][1]["input"].strip())
    assert request["params"]["name"] == "llm_gateway_call"
    assert request["params"]["arguments"]["provider"] == "phi4"


def _install_predictive_fixtures(module, monkeypatch):
    monkeypatch.setattr(module, "_ram_ok", lambda: True)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    monkeypatch.setattr(module, "load_history", lambda: {"disk": [], "ram": [], "alerts": []})
    monkeypatch.setattr(module, "save_history", lambda _history: None)
    monkeypatch.setattr(module, "time", types.SimpleNamespace(time=lambda: 1700000000.0))
    monkeypatch.setattr(module.glob, "glob", lambda _pattern: [])

    def synthetic_run(args, **kwargs):
        if args == ["df", "/"]:
            output = "Filesystem 1024-blocks Used Available Capacity Mounted on\nsynthetic 100 50 50 50% /\n"
        elif args == ["free"]:
            output = "Mem: 1000 500 0 0 0 0\n"
        else:
            pytest.fail(f"unexpected predictive command: {args}")
        return types.SimpleNamespace(stdout=output, stderr="", returncode=0)

    monkeypatch.setattr(module, "subprocess", types.SimpleNamespace(run=synthetic_run))


@pytest.mark.parametrize(
    ("tool", "expected"),
    [
        ("predictive_scan", {"disk": {"disk_pct": 50, "trend": "stable", "alert": None, "samples": 1}, "ram": {"ram_pct": 50, "alert": None}, "logs": {"scanned": 0, "total_errors": 0, "findings": [], "alert": None}, "alerts_count": 0, "alerts": []}),
        ("predictive_disk", {"disk_pct": 50, "trend": "stable", "alert": None, "samples": 1}),
        ("predictive_ram", {"ram_pct": 50, "alert": None}),
        ("predictive_logs", {"scanned": 0, "total_errors": 0, "findings": [], "alert": None}),
    ],
    ids=["scan", "disk", "ram", "logs"],
)
def test_predictive_probes_use_synthetic_host_fixtures(tool, expected, tmp_path, monkeypatch):
    module = _load("fangbridge_predictive", f"sweep_{tool}", tmp_path / tool, monkeypatch)
    _install_predictive_fixtures(module, monkeypatch)
    assert _payload(_call(module, tool, {})) == expected


def test_causal_trace_stubs_memory_subprocess_and_checks_request(tmp_path, monkeypatch):
    module = _load("fangbridge_predictive", "sweep_causal_trace", tmp_path / "causal", monkeypatch)
    monkeypatch.setattr(module, "_ram_ok", lambda: True)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    calls = []
    child = {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": "{\"id\":\"synthetic-id\"}"}]}}

    def synthetic_run(args, **kwargs):
        calls.append((args, kwargs))
        return types.SimpleNamespace(stdout=json.dumps(child), stderr="", returncode=0)

    monkeypatch.setattr(module, "subprocess", types.SimpleNamespace(run=synthetic_run))
    assert _payload(_call(module, "causal_trace", {"cause": "synthetic cause", "effect": "synthetic effect"})) == {
        "stored": True, "id": "synthetic-id"
    }
    assert len(calls) == 1
    request = json.loads(calls[0][1]["input"].strip())
    assert request["params"] == {
        "name": "memory_store",
        "arguments": {"content": "CAUSE: synthetic cause → EFFECT: synthetic effect", "collection": "observation", "tags": ["causal-trace", "predictive"]},
    }


def test_prompt_optimize_uses_local_heuristic(tmp_path, monkeypatch):
    module = _load("fangbridge_prompt_optimizer", "sweep_prompt_optimize", tmp_path / "prompt", monkeypatch)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    assert _payload(_call(module, "prompt_optimize", {"prompt": "hello", "method": "heuristic"})) == {
        "compressed": "hello", "original_tokens": 1, "compressed_tokens": 1,
        "saved_pct": 0.0, "method": "heuristic", "cost": "0 tokens",
    }


def test_rate_stats_uses_fresh_synthetic_limiter(tmp_path, monkeypatch):
    module = _load("fangbridge_rate_limiter", "sweep_rate_stats", tmp_path / "rate", monkeypatch)
    expected = {"ips_tracked": 0, "blocked_total": 0, "max_per_window": 100, "window_secs": 60}
    monkeypatch.setattr(module, "_limiter", types.SimpleNamespace(stats=lambda: expected))
    assert _payload(_call(module, "rate_stats", {})) == expected


def test_classify_uses_exact_synthetic_router_result(tmp_path, monkeypatch):
    module = _load("fangbridge_router_thin", "sweep_classify", tmp_path / "router", monkeypatch)
    observed = []

    async def synthetic_classify(query):
        observed.append(query)
        return {"domain": "general", "confidence": 0.5, "intents": [], "catalog_version": "synthetic-catalog"}

    monkeypatch.setattr(module.router, "classify", synthetic_classify)
    assert _payload(_call(module, "classify", {"query": "synthetic query"})) == {
        "domain": "general", "confidence": 0.5, "intents": [], "catalog_version": "synthetic-catalog"
    }
    assert observed == ["synthetic query"]


def _install_sentinel_gates(module, monkeypatch):
    monkeypatch.setattr(module, "_ram_ok", lambda: True)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)


@pytest.mark.parametrize(
    ("tool", "kind"),
    [
        ("sentinel_report", "report"),
        ("sentinel_network_recover", "network-inert"),
        ("sentinel_backup", "backup"),
        ("sentinel_rollback", "rollback-inert"),
        ("sentinel_autosave", "backup"),
        ("sentinel_autorestore", "restore"),
    ],
    ids=["report", "network-inert", "backup", "rollback-inert", "autosave", "autorestore"],
)
def test_sentinel_tools_use_synthetic_probes_and_safe_branches(tool, kind, tmp_path, monkeypatch):
    module = _load("fangbridge_sentinel", f"sweep_{tool}", tmp_path / tool, monkeypatch)
    _install_sentinel_gates(module, monkeypatch)
    backup = {
        "backup_dir": "/synthetic/backups/settings_20270101-000000",
        "files": 0,
        "files_list": [],
        "skipped": ["config.toml", "mcp.json", "policy.toml", "CAPABILITY-REGISTRY.txt"],
    }
    if kind == "report":
        monkeypatch.setattr(module, "sentinel_scan", lambda: {"errors": 0, "warnings": 0, "anomalies": [], "diagnostics": {"internet": True, "dns_servers": ["192.0.2.53"]}})
        monkeypatch.setattr(module, "_run_fixed", lambda *_a, **_k: types.SimpleNamespace(stdout="active\n", returncode=0))
        monkeypatch.setattr(module.time, "time", lambda: 1700000000)
        expected = {
            "ts": 1700000000,
            "sections": {
                "sentinel": {"errors": 0, "warnings": 0, "anomalies": [], "diagnostics": {"internet": True, "dns_servers": ["192.0.2.53"]}},
                "network": {"online": True, "dns": ["192.0.2.53"]},
                "services": {"fangbridge-gateway": "active", "fangbridge-memory": "active", "bluetooth": "active", "NetworkManager": "active"},
                "ai_analysis": {"status": "removed_no_egress", "note": "diagnostics stay local (Fase260)"},
            },
        }
    elif kind == "network-inert":
        monkeypatch.setattr(module, "_ping_online", lambda: False)
        expected = {
            "status": "gated_inert", "executed": False,
            "reason": "network restart is destructive: explicit operator_ok and plan required",
            "required": {"operator_ok": True, "plan": ["renew_dhcp", "restart_networkmanager"]},
            "proposed_plan": ["renew_dhcp", "restart_networkmanager"], "online": False,
        }
    elif kind == "backup":
        monkeypatch.setattr(module, "backup_settings", lambda: backup)
        expected = backup
    elif kind == "rollback-inert":
        expected = {
            "status": "gated_inert", "executed": False,
            "reason": "rollback overwrites settings: explicit operator_ok and a plan of filenames required",
            "required": {"operator_ok": True, "plan": ["CAPABILITY-REGISTRY.txt", "config.toml", "mcp.json", "policy.toml"]},
            "proposed_plan": ["config.toml", "mcp.json", "policy.toml", "CAPABILITY-REGISTRY.txt"],
        }
    elif kind == "restore":
        monkeypatch.setattr(module, "sentinel_scan", lambda: {"errors": 0, "anomalies": [], "warnings": 0})
        expected = {"status": "healthy", "executed": False, "errors": 0, "anomalies": 0}
    else:
        raise AssertionError(f"unknown sentinel fixture: {kind}")
    assert _payload(_call(module, tool, {})) == expected


def test_save_observation_uses_synthetic_engram_dispatch(tmp_path, monkeypatch):
    module = _load("fangbridge_session", "sweep_save_observation", tmp_path / "session", monkeypatch)
    calls = []
    monkeypatch.setattr(module, "engram_call", lambda method, params: calls.append((method, params)) or {"ok": True})
    assert _payload(
        _call(module, "save_observation", {"title": "synthetic observation", "type": "discovery", "content": "offline fixture"})
    ) == {"saved": True}
    assert calls == [
        (
            "tools/call",
            {"name": "mem_save", "arguments": {"title": "synthetic observation", "type": "discovery", "content": "offline fixture", "scope": "project", "project": "utente"}},
        )
    ]


def test_engram_search_uses_synthetic_local_result(tmp_path, monkeypatch):
    module = _load("fangbridge_engram_bridge", "sweep_engram_search", tmp_path / "engram-search", monkeypatch)
    observed = []
    fixture = [{"id": "engram-1", "content": "synthetic memory", "score": 0.75, "source": "engram"}]

    def synthetic_search(query, top_k=3):
        observed.append((query, top_k))
        return fixture

    monkeypatch.setattr(module, "engram_search", synthetic_search)
    assert _payload(_call(module, "engram_search", {"query": "synthetic query", "top_k": 2})) == fixture
    assert observed == [("synthetic query", 2)]


def test_sentinel_scan_uses_synthetic_read_only_scan(tmp_path, monkeypatch):
    module = _load("fangbridge_sentinel", "sweep_sentinel_scan", tmp_path / "sentinel-scan", monkeypatch)
    _install_sentinel_gates(module, monkeypatch)
    fixture = {"errors": 0, "warnings": 1, "anomalies": [{"kind": "synthetic", "message": "fixture-only"}], "diagnostics": {"internet": False, "dns_servers": []}}
    monkeypatch.setattr(module, "sentinel_scan", lambda: fixture)
    assert _payload(_call(module, "sentinel_scan", {})) == fixture


def test_unified_search_uses_synthetic_local_layers_and_fixed_clock(tmp_path, monkeypatch):
    module = _load("fangbridge_unified_search", "sweep_unified_search", tmp_path / "unified-search", monkeypatch)
    memory = [{"id": "memory-1", "content": "memory fixture", "score": 0.9, "source": "memory", "collection": "test"}]
    engram = [{"id": "engram-1", "content": "engram fixture", "score": 0.5, "source": "engram", "type": "test"}]
    database = [{"id": "db-1", "content": "db fixture", "score": 0.3, "source": "db"}]
    calls = []

    def fixture_search(layer, result):
        def search(query, top_k):
            calls.append((layer, query, top_k))
            return result
        return search

    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    monkeypatch.setattr(module, "search_memory", fixture_search("memory", memory))
    monkeypatch.setattr(module, "search_engram", fixture_search("engram", engram))
    monkeypatch.setattr(module, "search_db", fixture_search("db", database))
    monkeypatch.setattr(module.time, "time", lambda: 1700000000.0)
    assert _payload(_call(module, "unified_search", {"query": "synthetic query", "top_k": 3})) == {
        "query": "synthetic query",
        "layers": {"memory": {"found": 1, "results": memory}, "engram": {"found": 1, "results": engram}, "db": {"found": 1, "results": database}},
        "fused": [{**memory[0], "rrf_score": 0.0164}, {**engram[0], "rrf_score": 0.0164}, {**database[0], "rrf_score": 0.0164}],
        "ts": 1700000000.0,
        "total_found": 3,
    }
    assert calls == [("memory", "synthetic query", 3), ("engram", "synthetic query", 3), ("db", "synthetic query", 3)]


def test_optimizer_cache_stats_returns_exact_fresh_cache_payload(tmp_path, monkeypatch):
    module = _load("fangbridge_optimizer", "sweep_optimizer_cache_stats", tmp_path / "optimizer-cache", monkeypatch)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    assert _payload(_call(module, "optimizer_cache_stats", {})) == {
        "size": 0,
        "hits": 0,
        "misses": 0,
        "hit_rate": 0,
        "api_calls_saved": 0,
        "estimated_tokens_saved": 0,
    }


def test_code_generate_uses_synthetic_gateway_and_exact_output(tmp_path, monkeypatch):
    module = _load("fangbridge_writer", "sweep_code_generate", tmp_path / "writer", monkeypatch)
    calls = []
    gateway_payload = {"text": "def answer():\n    return 42", "provider": "synthetic-local"}
    gateway_response = {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {"content": [{"type": "text", "text": json.dumps(gateway_payload)}]},
    }

    def synthetic_run(args, **kwargs):
        calls.append((args, kwargs))
        return types.SimpleNamespace(stdout=json.dumps(gateway_response), stderr="", returncode=0)

    monkeypatch.setattr(module, "subprocess", types.SimpleNamespace(run=synthetic_run))
    assert _payload(
        _call(module, "code_generate", {"description": "return the integer 42", "provider": "deepseek"})
    ) == {
        "code": "def answer():\n    return 42",
        "lang": "python",
        "provider": "synthetic-local",
        "sync": True,
    }
    assert len(calls) == 1
    request = json.loads(calls[0][1]["input"].strip())
    assert request["method"] == "tools/call"
    assert request["params"]["name"] == "llm_gateway_call"
    assert request["params"]["arguments"]["provider"] == "deepseek"
    assert "return the integer 42" in request["params"]["arguments"]["prompt"]


def test_audit_record_uses_fixed_timestamp_and_temporary_database(tmp_path, monkeypatch):
    module = _load("fangbridge_audit", "sweep_audit_record", tmp_path / "audit-home", monkeypatch)

    class FixedDateTime:
        @classmethod
        def now(cls):
            from datetime import datetime
            return datetime(2027, 1, 1, 12, 0, 0)

    monkeypatch.setattr(module, "datetime", FixedDateTime)
    arguments = {"fixture": "synthetic-audit"}
    try:
        assert _payload(
            _call(
                module,
                "audit_record",
                {"agent": "s6-fixture", "tool": "fixture_ping", "params": arguments},
            )
        ) == {"recorded": True, "timestamp": "2027-01-01T12:00:00"}
        assert module.DB_PATH.startswith(str(tmp_path / "audit-home"))
    finally:
        module.conn.close()


def test_auth_create_key_stubs_entropy_and_clock_under_temporary_home(tmp_path, monkeypatch):
    module = _load("fangbridge_auth", "sweep_auth_create_key", tmp_path / "auth-home", monkeypatch)
    monkeypatch.setattr(module.secrets, "token_urlsafe", lambda length: "synthetic-key-material")
    monkeypatch.setattr(module.time, "time", lambda: 1700000000.0)
    try:
        assert _payload(
            _call(module, "auth_create_key", {"tenant_id": "synthetic-tenant"})
        ) == {
            "key": "fb_synthetic-key-material",
            "tenant": "synthetic-tenant",
            "role": "viewer",
        }
        assert module.DB.startswith(str(tmp_path / "auth-home"))
    finally:
        module.c.close()


def test_code_review_uses_exact_local_gate_fixture_without_ai(tmp_path, monkeypatch):
    home = tmp_path / "code-agent-home"
    module = _load("fangbridge_code_agent", "sweep_code_review", home, monkeypatch)
    source = tmp_path / "synthetic_review.py"
    source.write_text("def sample():\n    return 42\n", encoding="utf-8")
    monkeypatch.setattr(module, "BASE_DIR", tmp_path)
    monkeypatch.setattr(module, "_ram_ok", lambda: True)
    monkeypatch.setattr(module, "rate_check", lambda _ip: True)
    expected_gate = {
        "file": str(source),
        "gates": {
            "size": {"value": 0.0, "limit": 50, "ok": True},
            "lines": {"value": 3, "limit": 500, "ok": True},
            "syntax": {"ok": True},
            "complexity": {"value": 1, "limit": 20, "ok": True},
            "security": {"ok": True, "issues": []},
        },
        "passed": True,
    }
    assert _payload(
        _call(module, "code_review", {"filepath": str(source), "include_ai": False})
    ) == {
        "gate": expected_gate,
        "ai_review": {"issues": [], "summary": "AI review not requested (include_ai=false)"},
        "passed": True,
    }


def test_sequential_run_uses_synthetic_chain_and_exact_payload(tmp_path, monkeypatch):
    module = _load("fangbridge_sequential", "sweep_sequential_run", tmp_path / "sequential-home", monkeypatch)
    calls = []

    class SyntheticResult:
        def to_dict(self):
            return {"status": "completed", "query": "synthetic query", "steps": [{"name": "fixture", "ok": True}]}

    class SyntheticChain:
        async def run(self, query):
            calls.append(query)
            return SyntheticResult()

    monkeypatch.setattr(module, "standard_chain", SyntheticChain)
    assert _payload(_call(module, "sequential_run", {"query": "synthetic query"})) == {
        "status": "completed",
        "query": "synthetic query",
        "steps": [{"name": "fixture", "ok": True}],
    }
    assert calls == ["synthetic query"]
