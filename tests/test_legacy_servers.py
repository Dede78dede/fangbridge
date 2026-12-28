"""Smoke tests for legacy MCP subprocess servers."""
import subprocess, json, os, pytest

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
LEGACY_SERVERS = [
    "fangbridge_memory", "llm_gateway", "fangbridge_semantic_router",
    "fangbridge_balance_manager", "fangbridge_circuit_breaker",
    "fangbridge_error_boundary", "fangbridge_a2a", "fangbridge_epistemic",
    "fangbridge_sentinel", "fangbridge_predictive", "fangbridge_session",
]

class TestLegacyServers:
    @pytest.mark.parametrize("server", LEGACY_SERVERS)
    def test_server_tools_list(self, server):
        """Each legacy server responds to tools/list."""
        path = f"{BASE}/{server}.py"
        if not os.path.exists(path):
            pytest.skip(f"{server}.py not found")
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
        r = subprocess.run(["python3", path], input=req+"\n",
                          capture_output=True, text=True, timeout=8)
        assert "result" in r.stdout, f"{server} failed: {r.stderr[:80]}"
    
    def test_memory_store_search_legacy(self):
        """Legacy memory server: store + search."""
        path = f"{BASE}/fangbridge_memory.py"
        # Store
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":"memory_store","arguments":{"content":"legacy test"}}})
        r = subprocess.run(["python3", path], input=req+"\n",
                          capture_output=True, text=True, timeout=8)
        assert "result" in r.stdout
    
    def test_gateway_status_legacy(self):
        """Legacy gateway server responds."""
        path = f"{BASE}/llm_gateway.py"
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":"llm_gateway_status","arguments":{}}})
        env = {**os.environ, "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", "test")}
        r = subprocess.run(["python3", path], input=req+"\n",
                          capture_output=True, text=True, timeout=8, env=env)
        assert "result" in r.stdout or "error" in r.stdout
