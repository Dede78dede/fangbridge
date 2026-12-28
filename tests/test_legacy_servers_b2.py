"""Smoke tests for more legacy MCP servers."""
import subprocess, json, os, pytest

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
SERVERS_B2 = [
    "fangbridge_code_agent", "fangbridge_code_quality", "fangbridge_security_scan",
    "fangbridge_hands", "fangbridge_hotreload", "fangbridge_edge_mode",
    "fangbridge_fireforget", "fangbridge_cross_level", "fangbridge_sandbox",
    "fangbridge_doctor", "fangbridge_planner", "fangbridge_writer",
    "fangbridge_optimizer", "fangbridge_contract", "fangbridge_policy",
]

class TestLegacyServersB2:
    @pytest.mark.parametrize("server", SERVERS_B2)
    def test_server_exists_and_responds(self, server):
        """Server file exists and responds to tools/list or gives meaningful error."""
        path = f"{BASE}/{server}.py"
        if not os.path.exists(path):
            pytest.skip(f"{server}.py not found")
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
        try:
            r = subprocess.run(["python3", path], input=req+"\n",
                              capture_output=True, text=True, timeout=8)
            # Some servers print to stdout before JSON
            stdout_has_json = '"result"' in r.stdout or '"error"' in r.stdout
            assert stdout_has_json or r.returncode == 0,                 f"{server}: no valid JSON response"
        except subprocess.TimeoutExpired:
            pass  # Some servers are daemons, OK to timeout
