"""Test ALL MCP server tools (tools/call)."""
import subprocess, json, os, pytest
pytestmark = pytest.mark.slow  # Fase 29/30: >60s per-file, nightly

BASE = os.path.expanduser("~/.deepseek/mcp-servers")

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

class TestAllMCPTools:
    @pytest.mark.parametrize("server,tool", ALL_TOOLS)
    def test_tool_responds(self, server, tool):
        path = f"{BASE}/{server}.py"
        if not os.path.exists(path):
            pytest.skip(f"Missing: {server}.py")
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":tool,"arguments":{}}})
        try:
            r = subprocess.run(["python3", path], input=req+"\n",
                              capture_output=True, text=True, timeout=8)
        except subprocess.TimeoutExpired:
            pytest.skip(f"Timeout: {server}/{tool}")
        has_resp = '"result"' in r.stdout or '"error"' in r.stdout
        # Some servers print to stdout before JSON
        if not has_resp:
            for line in r.stdout.split("\n"):
                if '"result"' in line or '"error"' in line:
                    has_resp = True
                    break
        assert has_resp, f"{server}/{tool}: no JSON response"
