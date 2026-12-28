"""FASE H: API + SSE endpoint tests."""
import sys, os, json, subprocess, pytest
sys.path.insert(0, "src")
DEEPSEEK = os.path.expanduser("~/.deepseek")

class TestMCPEndpoints:
    def test_mcp_sse_endpoint_configured(self):
        """H1: SSE endpoints exist in mcp.json."""
        with open(f"{DEEPSEEK}/mcp.json") as f:
            config = json.load(f)
        # Fase 17/30: core is stdio-only via wrapper; SSE daemons retired.
        sse_servers = [k for k, v in config["servers"].items()
                       if (v.get("url") or "").endswith("/sse")]
        assert sse_servers == [], f"Unexpected SSE endpoints in core: {sse_servers}"
        assert len(config["servers"]) == 3  # core-lite default operator 2026-12-24
    
    def test_tui_bridge_sse_url(self):
        """H1: TUI bridge has correct SSE URL."""
        with open(f"{DEEPSEEK}/mcp.json") as f:
            config = json.load(f)
        # Fase 17: tui-bridge stopped/disabled, must not be in core.
        assert "fangbridge-tui-bridge" not in config["servers"]
    
    def test_llm_gateway_responds(self):
        """H4: Gateway MCP roundtrip works."""
        server = f"{DEEPSEEK}/mcp-servers/llm_gateway.py"
        req = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_status","arguments":{}}}\n'
        r = subprocess.run(['python3', server], input=req,
                          capture_output=True, text=True, timeout=30)
        assert '"result"' in r.stdout

class TestRateLimit:
    def test_rate_limiter_server_exists(self):
        """H3: Rate limiter MCP server responds."""
        server = f"{DEEPSEEK}/mcp-servers/fangbridge_rate_limiter.py"
        if os.path.exists(server):
            req = '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}\n'
            r = subprocess.run(['python3', server], input=req,
                              capture_output=True, text=True, timeout=10)
            assert '"result"' in r.stdout
        else:
            # Rate limiter might be integrated into other servers
            server = f"{DEEPSEEK}/mcp-servers/llm_gateway.py"
            req = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_rate_stats","arguments":{}}}\n'
            r = subprocess.run(['python3', server], input=req,
                              capture_output=True, text=True, timeout=10)
            assert '"result"' in r.stdout
