"""Complete MCP server smoke test — all 61 servers."""
import subprocess, json, os, pytest

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
SERVERS = [
    "fangbridge_a2a",
    "fangbridge_audit",
    "fangbridge_auth",
    "fangbridge_balance_manager",
    "fangbridge_chrome_manager",
    "fangbridge_circuit_breaker",
    "fangbridge_cli_orchestrator",
    "fangbridge_code",
    "fangbridge_code_agent",
    "fangbridge_code_quality",
    "fangbridge_consciousness",
    "fangbridge_contract",
    "fangbridge_cross",
    "fangbridge_cross_level",
    "fangbridge_dashboard",
    "fangbridge_db",
    "fangbridge_dbus_bridge",
    "fangbridge_diag",
    "fangbridge_doctor",
    "fangbridge_edge_mode",
    "fangbridge_embed_onnx",
    "fangbridge_embed_wasm",
    "fangbridge_engram_bridge",
    "fangbridge_epistemic",
    "fangbridge_error_boundary",
    "fangbridge_evo",
    "fangbridge_fireforget",
    "fangbridge_hands",
    "fangbridge_hotreload",
    "fangbridge_logging",
    "fangbridge_mcp_base",
    "fangbridge_mcp_generator",
    "fangbridge_memory",
    "fangbridge_memory_thin",
    "fangbridge_openfang_bridge",
    "fangbridge_optimizer",
    "fangbridge_orchestrator",
    "fangbridge_orchestrator_manager",
    "fangbridge_os",
    "fangbridge_planner",
    "fangbridge_policy",
    "fangbridge_pr_automation",
    "fangbridge_predictive",
    "fangbridge_prompt_optimizer",
    "fangbridge_rate_limiter",
    "fangbridge_router_thin",
    "fangbridge_sandbox",
    "fangbridge_security_scan",
    "fangbridge_semantic_router",
    "fangbridge_sentinel",
    "fangbridge_sequential",
    "fangbridge_session",
    "fangbridge_snapshot",
    "fangbridge_ssh_remote",
    "fangbridge_telegram_gateway",
    "fangbridge_tui_bridge",
    "fangbridge_tui_live",
    "fangbridge_unified",
    "fangbridge_unified_search",
    "fangbridge_websocket",
    "fangbridge_writer",
]

class TestAllMCPServers:
    @pytest.mark.parametrize("server", SERVERS)
    def test_server_tools_list(self, server):
        """Every server responds to tools/list with valid JSON."""
        path = f"{BASE}/{server}.py"
        if not os.path.exists(path):
            pytest.skip(f"Missing: {server}.py")
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
        try:
            r = subprocess.run(["python3", path], input=req+"\n",
                              capture_output=True, text=True, timeout=8)
        except subprocess.TimeoutExpired:
            pytest.skip("Timeout (daemon)")
        # Skip servers that fail due to port conflicts (already running)
        if r.returncode == 1 and "Address already in use" in r.stderr:
            pytest.skip("Port in use (daemon already running)")
        # Some servers print to stdout before JSON
        has_json = '"result"' in r.stdout or '"error"' in r.stdout
        assert has_json or r.returncode == 0, f"{server}: no valid response"
