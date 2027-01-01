"""Legacy MCP tool-call inventory plus deterministic offline contracts."""
import subprocess, json, os, pytest, sys
from pathlib import Path

pytestmark = pytest.mark.slow

BASE = Path(__file__).resolve().parents[1] / "mcp-servers"
REPOSITORY_ROOT = BASE.parent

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
    raise RuntimeError("external and child-process operations are blocked in this test")

socket.create_connection = _blocked
socket.getaddrinfo = _blocked
socket.gethostbyname = _blocked
socket.gethostbyaddr = _blocked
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
socket.socket.accept = _blocked
socket.socket.send = _blocked
socket.socket.sendall = _blocked
socket.socket.sendto = _blocked
urllib.request.urlopen = _blocked
urllib.request.urlretrieve = _blocked
subprocess.run = _blocked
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


def _safe_tool_call(server: str, tool: str, arguments: dict, home: Path) -> dict:
    """Call only a deterministic local tool with an isolated HOME."""
    home.mkdir(parents=True, exist_ok=True)
    env = {
        key: os.environ[key]
        for key in ("PATH", "SYSTEMROOT", "WINDIR", "TMP", "TEMP", "TMPDIR", "LANG", "LC_ALL")
        if key in os.environ
    }
    env.update({
        "HOME": str(home),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": os.pathsep.join((str(REPOSITORY_ROOT / "src"), str(BASE))),
    })
    guard_dir = home / "offline-python"
    guard_dir.mkdir(parents=True, exist_ok=True)
    (guard_dir / "sitecustomize.py").write_text(_OFFLINE_SITE, encoding="utf-8")
    guard_log = home / "offline-guard.log"
    env["FANGBRIDGE_OFFLINE_GUARD_LOG"] = str(guard_log)
    env["PYTHONPATH"] = os.pathsep.join(
        (str(guard_dir), str(REPOSITORY_ROOT / "src"), str(BASE))
    )
    request = {
        "jsonrpc": "2.0",
        "id": 17,
        "method": "tools/call",
        "params": {"name": tool, "arguments": arguments},
    }
    completed = subprocess.run(
        [sys.executable, str(BASE / f"{server}.py")],
        input=json.dumps(request) + "\n",
        capture_output=True,
        text=True,
        timeout=8,
        cwd=REPOSITORY_ROOT,
        env=env,
    )
    assert not guard_log.exists() or not guard_log.read_text(encoding="utf-8"), (
        f"{server}/{tool} attempted an external/process side effect"
    )
    assert completed.returncode == 0, f"{server}: {completed.stderr[-500:]}"
    responses = []
    for line in completed.stdout.splitlines():
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and candidate.get("id") == 17:
            responses.append(candidate)
    assert len(responses) == 1, f"{server}/{tool}: expected one JSON-RPC response"
    response = responses[0]
    assert response.get("jsonrpc") == "2.0" and response.get("id") == 17
    assert set(response) == {"jsonrpc", "id", "result"}, response
    result = response["result"]
    assert isinstance(result, dict) and result.get("isError") is not True, result
    content = result.get("content")
    assert content and content[0].get("type") == "text", result
    return json.loads(content[0]["text"])

ALL_TOOLS = [
    ("fangbridge_a2a", "a2a_call"),
    ("fangbridge_audit", "audit_record"),
    ("fangbridge_auth", "auth_create_key"),
    ("fangbridge_balance_manager", "balance_status"),
    ("fangbridge_balance_manager", "balance_force"),
    ("fangbridge_chrome_manager", "chrome_status"),
    ("fangbridge_chrome_manager", "chrome_stop"),
    ("fangbridge_chrome_manager", "chrome_restore"),
    ("fangbridge_chrome_manager", "chrome_kill"),
    ("fangbridge_chrome_manager", "chrome_auto"),
    ("fangbridge_circuit_breaker", "breaker_check"),
    ("fangbridge_cli_orchestrator", "cli_detect"),
    ("fangbridge_cli_orchestrator", "cli_invoke"),
    ("fangbridge_code", "code_parse"),
    ("fangbridge_code_agent", "code_review"),
    ("fangbridge_code_quality", "quality_complexity"),
    ("fangbridge_consciousness", "consciousness_start"),
    ("fangbridge_consciousness", "consciousness_stop"),
    ("fangbridge_consciousness", "consciousness_status"),
    ("fangbridge_consciousness", "consciousness_pulse"),
    ("fangbridge_contract", "reflective_loop"),
    ("fangbridge_cross", "cross_inject"),
    ("fangbridge_cross_level", "cross_pipeline"),
    ("fangbridge_dashboard", "stato"),
    ("fangbridge_dbus_bridge", "dbus_event"),
    ("fangbridge_doctor", "doctor"),
    ("fangbridge_edge_mode", "edge_detect"),
    ("fangbridge_edge_mode", "edge_apply"),
    ("fangbridge_engram_bridge", "engram_to_memory"),
    ("fangbridge_engram_bridge", "engram_bidirectional"),
    ("fangbridge_engram_bridge", "engram_sync"),
    ("fangbridge_engram_bridge", "engram_search"),
    ("fangbridge_epistemic", "epistemic_check"),
    ("fangbridge_error_boundary", "error_health"),
    ("fangbridge_error_boundary", "error_can_proceed"),
    ("fangbridge_error_boundary", "error_emergency"),
    ("fangbridge_fireforget", "fire_dispatch"),
    ("fangbridge_hands", "llm_gateway_call"),
    ("fangbridge_hotreload", "hotreload_server"),
    ("fangbridge_memory", "memory_store"),
    ("fangbridge_memory_thin", "memory_store"),
    ("fangbridge_optimizer", "optimizer_cache_stats"),
    ("fangbridge_optimizer", "optimizer_budget_predict"),
    ("fangbridge_optimizer", "optimizer_context_inject"),
    ("fangbridge_orchestrator", "orchestrate"),
    ("fangbridge_orchestrator", "orchestrate_status"),
    ("fangbridge_orchestrator_manager", "orch_warm"),
    ("fangbridge_os", "os_network_status"),
    ("fangbridge_os", "os_backup_trigger"),
    ("fangbridge_os", "os_notify"),
    ("fangbridge_planner", "planner_plan"),
    ("fangbridge_policy", "policy_check"),
    ("fangbridge_pr_automation", "pr_create"),
    ("fangbridge_predictive", "predictive_scan"),
    ("fangbridge_predictive", "predictive_disk"),
    ("fangbridge_predictive", "predictive_ram"),
    ("fangbridge_predictive", "predictive_logs"),
    ("fangbridge_predictive", "causal_trace"),
    ("fangbridge_prompt_optimizer", "prompt_optimize"),
    ("fangbridge_rate_limiter", "rate_check"),
    ("fangbridge_rate_limiter", "rate_stats"),
    ("fangbridge_router_thin", "classify"),
    ("fangbridge_sandbox", "sandbox_create"),
    ("fangbridge_sandbox", "sandbox_execute"),
    ("fangbridge_security_scan", "security_secrets"),
    ("fangbridge_sentinel", "sentinel_scan"),
    ("fangbridge_sentinel", "sentinel_report"),
    ("fangbridge_sentinel", "sentinel_network_recover"),
    ("fangbridge_sentinel", "sentinel_backup"),
    ("fangbridge_sentinel", "sentinel_rollback"),
    ("fangbridge_sentinel", "sentinel_autosave"),
    ("fangbridge_sentinel", "sentinel_autorestore"),
    ("fangbridge_sequential", "sequential_run"),
    ("fangbridge_session", "save_observation"),
    ("fangbridge_snapshot", "snapshot_take"),
    ("fangbridge_snapshot", "snapshot_list"),
    ("fangbridge_ssh_remote", "ssh_bash"),
    ("fangbridge_telegram_gateway", "telegram_send"),
    ("fangbridge_unified", "stato"),
    ("fangbridge_unified_search", "unified_search"),
    ("fangbridge_writer", "code_generate"),
]


MCP_SWEEP_SKIPS = {
    ("fangbridge_dashboard", "stato"): (
        "no MCP stdio transport: this source is an HTTP static-file listener on port 4203; "
        "Owner: Andrea; remedy: provide a separate approved deployment/HTTP fixture"
    ),
}


def _contract(path: str, name: str, **params: str) -> tuple[str, str, dict[str, str]]:
    return path, name, params


# Each inventory pair names the exact collected test item(s) that exercise it.
# Parametrized contracts select the case by call-spec values, not by searching
# source text or documentation for tool-name substrings.
MCP_SWEEP_CONTRACTS = {
    ("fangbridge_a2a", "a2a_call"): (_contract("tests/test_mcp_real_coverage.py", "test_a2a_call_uses_synthetic_remote_result"),),
    ("fangbridge_audit", "audit_record"): (_contract("tests/test_mcp_sweep_contracts.py", "test_audit_record_uses_fixed_timestamp_and_temporary_database"),),
    ("fangbridge_auth", "auth_create_key"): (_contract("tests/test_mcp_sweep_contracts.py", "test_auth_create_key_stubs_entropy_and_clock_under_temporary_home"),),
    ("fangbridge_balance_manager", "balance_status"): (_contract("tests/test_mcp_real_coverage.py", "test_balance_status_is_stubbed_before_monitor_thread_starts"),),
    ("fangbridge_balance_manager", "balance_force"): (_contract("tests/test_mcp_sweep_contracts.py", "test_balance_force_uses_inert_monitor_and_exact_payload"),),
    ("fangbridge_chrome_manager", "chrome_status"): (_contract("tests/test_mcp_real_coverage.py", "test_chrome_status_uses_synthetic_empty_process_inventory"),),
    ("fangbridge_chrome_manager", "chrome_stop"): (_contract("tests/test_mcp_sweep_contracts.py", "test_chrome_lifecycle_uses_synthetic_empty_inventory", tool="chrome_stop"),),
    ("fangbridge_chrome_manager", "chrome_restore"): (_contract("tests/test_mcp_sweep_contracts.py", "test_chrome_lifecycle_uses_synthetic_empty_inventory", tool="chrome_restore"),),
    ("fangbridge_chrome_manager", "chrome_kill"): (_contract("tests/test_mcp_sweep_contracts.py", "test_chrome_lifecycle_uses_synthetic_empty_inventory", tool="chrome_kill"),),
    ("fangbridge_chrome_manager", "chrome_auto"): (_contract("tests/test_mcp_sweep_contracts.py", "test_chrome_lifecycle_uses_synthetic_empty_inventory", tool="chrome_auto"),),
    ("fangbridge_circuit_breaker", "breaker_check"): (_contract("tests/test_mcp_real_coverage.py", "test_historic_callsite_has_exact_expected_rpc_error", server="fangbridge_circuit_breaker", tool="breaker_check"),),
    ("fangbridge_cli_orchestrator", "cli_detect"): (_contract("tests/test_mcp_real_coverage.py", "test_cli_detect_uses_exact_synthetic_which_results"),),
    ("fangbridge_cli_orchestrator", "cli_invoke"): (_contract("tests/test_mcp_sweep_contracts.py", "test_cli_invoke_returns_exact_unknown_tool_payload_without_subprocess"),),
    ("fangbridge_code", "code_parse"): (_contract("tests/test_all_mcp_tools.py", "test_code_parse_returns_exact_synthetic_structure"),),
    ("fangbridge_code_agent", "code_review"): (_contract("tests/test_mcp_sweep_contracts.py", "test_code_review_uses_exact_local_gate_fixture_without_ai"),),
    ("fangbridge_code_quality", "quality_complexity"): (_contract("tests/test_all_mcp_tools.py", "test_quality_complexity_returns_exact_synthetic_score"),),
    ("fangbridge_consciousness", "consciousness_start"): (_contract("tests/test_mcp_sweep_contracts.py", "test_consciousness_start_uses_stubbed_service_and_inert_thread"),),
    ("fangbridge_consciousness", "consciousness_stop"): (_contract("tests/test_mcp_sweep_contracts.py", "test_consciousness_inactive_branches_are_exact", tool="consciousness_stop"),),
    ("fangbridge_consciousness", "consciousness_status"): (_contract("tests/test_mcp_sweep_contracts.py", "test_consciousness_inactive_branches_are_exact", tool="consciousness_status"),),
    ("fangbridge_consciousness", "consciousness_pulse"): (_contract("tests/test_mcp_sweep_contracts.py", "test_consciousness_pulse_is_an_exact_rpc_error_not_success"),),
    ("fangbridge_contract", "reflective_loop"): (_contract("tests/test_mcp_real_coverage.py", "test_legacy_reflective_loop_name_returns_exact_unknown_tool_error"),),
    ("fangbridge_cross", "cross_inject"): (_contract("tests/test_mcp_real_coverage.py", "test_cross_inject_dispatch_uses_synthetic_memory_context"),),
    ("fangbridge_cross_level", "cross_pipeline"): (_contract("tests/test_mcp_real_coverage.py", "test_cross_pipeline_dispatch_uses_synthetic_pipeline_result"),),
    ("fangbridge_dbus_bridge", "dbus_event"): (_contract("tests/test_mcp_sweep_contracts.py", "test_dbus_event_uses_fixed_clock_and_fast_path"),),
    ("fangbridge_doctor", "doctor"): (_contract("tests/test_mcp_real_coverage.py", "test_doctor_returns_exact_report_with_synthetic_host_probes"),),
    ("fangbridge_edge_mode", "edge_detect"): (_contract("tests/test_mcp_real_coverage.py", "test_edge_detect_returns_exact_synthetic_profile"),),
    ("fangbridge_edge_mode", "edge_apply"): (_contract("tests/test_mcp_sweep_contracts.py", "test_edge_apply_returns_exact_standard_profile_with_stubbed_ram"),),
    ("fangbridge_engram_bridge", "engram_to_memory"): (
        _contract("tests/test_mcp_sweep_contracts.py", "test_engram_legacy_names_are_exact_rpc_errors_in_core_slim", tool="engram_to_memory"),
        _contract("tests/test_mcp_sweep_contracts.py", "test_engram_legacy_names_are_exact_rpc_errors_when_full_mode_advertises_them", tool="engram_to_memory"),
    ),
    ("fangbridge_engram_bridge", "engram_bidirectional"): (
        _contract("tests/test_mcp_sweep_contracts.py", "test_engram_legacy_names_are_exact_rpc_errors_in_core_slim", tool="engram_bidirectional"),
        _contract("tests/test_mcp_sweep_contracts.py", "test_engram_legacy_names_are_exact_rpc_errors_when_full_mode_advertises_them", tool="engram_bidirectional"),
    ),
    ("fangbridge_engram_bridge", "engram_sync"): (_contract("tests/test_mcp_sweep_contracts.py", "test_engram_sync_uses_synthetic_helpers_in_full_mode"),),
    ("fangbridge_engram_bridge", "engram_search"): (_contract("tests/test_mcp_sweep_contracts.py", "test_engram_search_uses_synthetic_local_result"),),
    ("fangbridge_epistemic", "epistemic_check"): (_contract("tests/test_all_mcp_tools.py", "test_epistemic_check_returns_exact_synthetic_decision"),),
    ("fangbridge_error_boundary", "error_health"): (_contract("tests/test_mcp_real_coverage.py", "test_error_health_uses_synthetic_system_metrics"),),
    ("fangbridge_error_boundary", "error_can_proceed"): (_contract("tests/test_mcp_sweep_contracts.py", "test_error_can_proceed_uses_synthetic_pressure_result"),),
    ("fangbridge_error_boundary", "error_emergency"): (_contract("tests/test_mcp_sweep_contracts.py", "test_error_emergency_stubs_cleanup_and_post_cleanup_metrics"),),
    ("fangbridge_fireforget", "fire_dispatch"): (_contract("tests/test_mcp_real_coverage.py", "test_fire_dispatch_uses_synthetic_dispatch_result"),),
    ("fangbridge_hands", "llm_gateway_call"): (_contract("tests/test_mcp_sweep_contracts.py", "test_hands_llm_gateway_call_uses_local_identity_route"),),
    ("fangbridge_hotreload", "hotreload_server"): (_contract("tests/test_mcp_real_coverage.py", "test_hotreload_missing_server_returns_exact_local_error"),),
    ("fangbridge_memory", "memory_store"): (_contract("tests/test_mcp_real_coverage.py", "test_memory_store_and_retrieve_use_only_temporary_home"),),
    ("fangbridge_memory_thin", "memory_store"): (_contract("tests/test_mcp_real_coverage.py", "test_memory_thin_wrapper_uses_fake_before_module_import"),),
    ("fangbridge_optimizer", "optimizer_cache_stats"): (_contract("tests/test_mcp_sweep_contracts.py", "test_optimizer_cache_stats_returns_exact_fresh_cache_payload"),),
    ("fangbridge_optimizer", "optimizer_budget_predict"): (_contract("tests/test_mcp_sweep_contracts.py", "test_optimizer_budget_predict_uses_synthetic_gemini_quota"),),
    ("fangbridge_optimizer", "optimizer_context_inject"): (_contract("tests/test_mcp_sweep_contracts.py", "test_optimizer_context_inject_stubs_memory_search"),),
    ("fangbridge_orchestrator", "orchestrate"): (_contract("tests/test_mcp_sweep_contracts.py", "test_orchestrate_uses_empty_task_fixture_and_frozen_clock"),),
    ("fangbridge_orchestrator", "orchestrate_status"): (_contract("tests/test_mcp_sweep_contracts.py", "test_orchestrate_status_is_exact_unknown_rpc_error"),),
    ("fangbridge_orchestrator_manager", "orch_warm"): (_contract("tests/test_mcp_real_coverage.py", "test_historic_callsite_has_exact_expected_rpc_error", server="fangbridge_orchestrator_manager", tool="orch_warm"),),
    ("fangbridge_os", "os_network_status"): (_contract("tests/test_mcp_real_coverage.py", "test_os_network_status_dispatch_uses_synthetic_result"),),
    ("fangbridge_os", "os_backup_trigger"): (_contract("tests/test_mcp_sweep_contracts.py", "test_os_backup_trigger_returns_exact_absent_script_result"),),
    ("fangbridge_os", "os_notify"): (_contract("tests/test_mcp_sweep_contracts.py", "test_os_notify_stubs_desktop_process"),),
    ("fangbridge_planner", "planner_plan"): (_contract("tests/test_mcp_sweep_contracts.py", "test_planner_plan_uses_synthetic_gateway_response"),),
    ("fangbridge_policy", "policy_check"): (_contract("tests/test_batch1.py", "test_policy_check"),),
    ("fangbridge_pr_automation", "pr_create"): (_contract("tests/test_mcp_real_coverage.py", "test_pr_create_dispatch_uses_synthetic_gh_result"),),
    ("fangbridge_predictive", "predictive_scan"): (_contract("tests/test_mcp_sweep_contracts.py", "test_predictive_probes_use_synthetic_host_fixtures", tool="predictive_scan"),),
    ("fangbridge_predictive", "predictive_disk"): (_contract("tests/test_mcp_sweep_contracts.py", "test_predictive_probes_use_synthetic_host_fixtures", tool="predictive_disk"),),
    ("fangbridge_predictive", "predictive_ram"): (_contract("tests/test_mcp_sweep_contracts.py", "test_predictive_probes_use_synthetic_host_fixtures", tool="predictive_ram"),),
    ("fangbridge_predictive", "predictive_logs"): (_contract("tests/test_mcp_sweep_contracts.py", "test_predictive_probes_use_synthetic_host_fixtures", tool="predictive_logs"),),
    ("fangbridge_predictive", "causal_trace"): (_contract("tests/test_mcp_sweep_contracts.py", "test_causal_trace_stubs_memory_subprocess_and_checks_request"),),
    ("fangbridge_prompt_optimizer", "prompt_optimize"): (_contract("tests/test_mcp_sweep_contracts.py", "test_prompt_optimize_uses_local_heuristic"),),
    ("fangbridge_rate_limiter", "rate_check"): (_contract("tests/test_mcp_real_coverage.py", "test_rate_check_returns_exact_first_request_quota"),),
    ("fangbridge_rate_limiter", "rate_stats"): (_contract("tests/test_mcp_sweep_contracts.py", "test_rate_stats_uses_fresh_synthetic_limiter"),),
    ("fangbridge_router_thin", "classify"): (_contract("tests/test_mcp_sweep_contracts.py", "test_classify_uses_exact_synthetic_router_result"),),
    ("fangbridge_sandbox", "sandbox_create"): (_contract("tests/test_mcp_real_coverage.py", "test_sandbox_create_list_destroy_cycle_uses_temporary_home"),),
    ("fangbridge_sandbox", "sandbox_execute"): (_contract("tests/test_critical.py", "test_sandbox_lifecycle_uses_temporary_home_and_removes_sandbox"),),
    ("fangbridge_security_scan", "security_secrets"): (_contract("tests/test_mcp_real_coverage.py", "test_security_secrets_scans_synthetic_code"),),
    ("fangbridge_sentinel", "sentinel_scan"): (_contract("tests/test_mcp_sweep_contracts.py", "test_sentinel_scan_uses_synthetic_read_only_scan"),),
    ("fangbridge_sentinel", "sentinel_report"): (_contract("tests/test_mcp_sweep_contracts.py", "test_sentinel_tools_use_synthetic_probes_and_safe_branches", tool="sentinel_report"),),
    ("fangbridge_sentinel", "sentinel_network_recover"): (_contract("tests/test_mcp_sweep_contracts.py", "test_sentinel_tools_use_synthetic_probes_and_safe_branches", tool="sentinel_network_recover"),),
    ("fangbridge_sentinel", "sentinel_backup"): (_contract("tests/test_mcp_sweep_contracts.py", "test_sentinel_tools_use_synthetic_probes_and_safe_branches", tool="sentinel_backup"),),
    ("fangbridge_sentinel", "sentinel_rollback"): (_contract("tests/test_mcp_sweep_contracts.py", "test_sentinel_tools_use_synthetic_probes_and_safe_branches", tool="sentinel_rollback"),),
    ("fangbridge_sentinel", "sentinel_autosave"): (_contract("tests/test_mcp_sweep_contracts.py", "test_sentinel_tools_use_synthetic_probes_and_safe_branches", tool="sentinel_autosave"),),
    ("fangbridge_sentinel", "sentinel_autorestore"): (_contract("tests/test_mcp_sweep_contracts.py", "test_sentinel_tools_use_synthetic_probes_and_safe_branches", tool="sentinel_autorestore"),),
    ("fangbridge_sequential", "sequential_run"): (_contract("tests/test_mcp_sweep_contracts.py", "test_sequential_run_uses_synthetic_chain_and_exact_payload"),),
    ("fangbridge_session", "save_observation"): (_contract("tests/test_mcp_sweep_contracts.py", "test_save_observation_uses_synthetic_engram_dispatch"),),
    ("fangbridge_snapshot", "snapshot_take"): (_contract("tests/test_mcp_real_coverage.py", "test_snapshot_take_dispatch_uses_synthetic_snapshot"),),
    ("fangbridge_snapshot", "snapshot_list"): (_contract("tests/test_batch1.py", "test_snapshot_lists_synthetic_fixture_with_limit"),),
    ("fangbridge_ssh_remote", "ssh_bash"): (_contract("tests/test_mcp_real_coverage.py", "test_ssh_bash_dispatch_uses_synthetic_transport_result"),),
    ("fangbridge_telegram_gateway", "telegram_send"): (_contract("tests/test_mcp_real_coverage.py", "test_telegram_send_without_credentials_is_exact_offline_outcome"),),
    ("fangbridge_unified", "stato"): (_contract("tests/test_mcp_real_coverage.py", "test_unified_state_uses_stubbed_local_probe_results"),),
    ("fangbridge_unified_search", "unified_search"): (_contract("tests/test_mcp_sweep_contracts.py", "test_unified_search_uses_synthetic_local_layers_and_fixed_clock"),),
    ("fangbridge_writer", "code_generate"): (_contract("tests/test_mcp_sweep_contracts.py", "test_code_generate_uses_synthetic_gateway_and_exact_output"),),
}


class TestAllMCPTools:
    def test_legacy_mcp_sweep_inventory_is_unique_and_explicit(self):
        assert len(ALL_TOOLS) == 81
        assert len(set(ALL_TOOLS)) == 81
        assert set(MCP_SWEEP_SKIPS) == {("fangbridge_dashboard", "stato")}
        assert len(set(ALL_TOOLS) - set(MCP_SWEEP_SKIPS)) == 80

    def test_every_sweep_pair_has_an_exact_collected_contract(self, request):
        expected = set(ALL_TOOLS) - set(MCP_SWEEP_SKIPS)
        assert set(MCP_SWEEP_CONTRACTS) == expected

        for pair, references in MCP_SWEEP_CONTRACTS.items():
            assert references, f"{pair} has no concrete test reference"
            for path, name, parameters in references:
                matches = []
                for item in request.session.items:
                    item_path = Path(item.path).resolve().relative_to(REPOSITORY_ROOT).as_posix()
                    if item_path != path or item.originalname != name:
                        continue
                    callspec = getattr(item, "callspec", None)
                    actual_parameters = callspec.params if callspec is not None else {}
                    if all(actual_parameters.get(key) == value for key, value in parameters.items()):
                        matches.append(item)
                assert len(matches) == 1, (
                    f"{pair} must resolve to exactly one collected case: "
                    f"{path}::{name} with {parameters}; got {len(matches)}"
                )
                item = matches[0]
                assert item.get_closest_marker("skip") is None, f"{pair} contract is skipped: {item.nodeid}"
                assert item.get_closest_marker("skipif") is None, f"{pair} contract is conditional: {item.nodeid}"
                assert item.get_closest_marker("xfail") is None, f"{pair} contract is xfailed: {item.nodeid}"

    @pytest.mark.parametrize("server,tool", MCP_SWEEP_SKIPS)
    def test_only_non_stdio_dashboard_case_is_skipped(self, server, tool):
        pytest.skip(f"{server}/{tool}: {MCP_SWEEP_SKIPS[(server, tool)]}")


def test_code_parse_returns_exact_synthetic_structure(tmp_path):
    source = tmp_path / "synthetic_parser_fixture.py"
    source.write_text(
        "def sample():\n    return 1\nclass Sample:\n    pass\n",
        encoding="utf-8",
    )
    payload = _safe_tool_call(
        "fangbridge_code", "code_parse", {"filepath": str(source)}, tmp_path / "home"
    )
    assert payload == {
        "file": str(source),
        "functions": ["sample"],
        "classes": ["Sample"],
        "lines": 2,
    }


def test_quality_complexity_returns_exact_synthetic_score(tmp_path):
    payload = _safe_tool_call(
        "fangbridge_code_quality", "quality_complexity", {"code": "x = 1"},
        tmp_path / "quality-home",
    )
    assert payload == {
        "grade": "A",
        "score": 100,
        "indicators": {
            "cyclomatic": 1,
            "volume": 2.0,
            "lines": 1,
            "functions": 0,
            "classes": 0,
            "maintainability": 100,
        },
    }


def test_epistemic_check_returns_exact_synthetic_decision(tmp_path):
    payload = _safe_tool_call(
        "fangbridge_epistemic", "epistemic_check",
        {"query": "Describe deterministic unit tests."}, tmp_path / "epistemic-home",
    )
    assert payload == {"answerable": True, "reason": "OK"}
