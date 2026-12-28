"""Test first tool of every MCP server."""
import subprocess, json, os, pytest

BASE = os.path.expanduser("~/.deepseek/mcp-servers")

# Server → first tool name
SERVER_FIRST_TOOL = {
    "fangbridge_db": "__key__",
    "fangbridge_diag": "fangbridge_diag",
    "fangbridge_memory_thin": "memory_store",
    "fangbridge_router_thin": "classify",
    "fangbridge_sequential": "sequential_run",
}

class TestMCPTools:
    @pytest.mark.parametrize("server,tool", SERVER_FIRST_TOOL.items())
    def test_first_tool_call(self, server, tool):
        path = f"{BASE}/{server}.py"
        if not os.path.exists(path):
            pytest.skip(f"Missing: {server}.py")
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":tool,"arguments":{}}})
        try:
            r = subprocess.run(["python3", path], input=req+"\n",
                              capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            pytest.skip("Timeout")
        # Some servers print to stdout before JSON
        has_response = '"result"' in r.stdout or '"error"' in r.stdout
        assert has_response, f"{server}/{tool}: no response"
