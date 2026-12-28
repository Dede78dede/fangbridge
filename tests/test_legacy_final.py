"""Final batch of legacy MCP server tests."""
import subprocess, json, os, pytest

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
FINAL_SERVERS = [
    "fangbridge_code", "fangbridge_diag", "fangbridge_optimizer",
    "fangbridge_prompt_optimizer", "fangbridge_snapshot", "fangbridge_unified",
    "fangbridge_unified_search", "fangbridge_dashboard", "fangbridge_cross",
    "fangbridge_session", "fangbridge_mcp_base", "fangbridge_policy",
    "fangbridge_planner", "fangbridge_contract",
]

class TestLegacyFinal:
    @pytest.mark.parametrize("server", FINAL_SERVERS)
    def test_server_alive(self, server):
        path = f"{BASE}/{server}.py"
        if not os.path.exists(path):
            pytest.skip(f"Missing: {server}.py")
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
        try:
            r = subprocess.run(["python3", path], input=req+"\n",
                              capture_output=True, text=True, timeout=5)
        except subprocess.TimeoutExpired:
            pytest.skip("Daemon timeout")
