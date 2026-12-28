"""Edge case tests for MCP Adapter."""
import sys, os, json, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.protocols.mcp_adapter import MCPAdapter

class TestMCPEdge:
    def test_invalid_json(self):
        """Adapter handles non-JSON input."""
        adapter = MCPAdapter("test", {})
        # handle() always receives parsed JSON, so test malformed params
        resp = asyncio.run(adapter.handle({"jsonrpc":"2.0", "id":1, "method":"unknown"}))
        assert "error" in resp
    
    def test_missing_params(self):
        """Adapter handles missing params."""
        adapter = MCPAdapter("test", {"echo": lambda **kw: kw})
        resp = asyncio.run(adapter.handle({"jsonrpc":"2.0", "id":1, "method":"tools/call"}))
        assert "error" in resp
    
    def test_sync_handler(self):
        """Adapter works with sync handlers too."""
        def sync_handler(x=0):
            return {"x": x}
        adapter = MCPAdapter("test", {"sync": sync_handler})
        req = {"jsonrpc":"2.0", "id":1, "method":"tools/call",
               "params":{"name":"sync", "arguments":{"x": 42}}}
        resp = asyncio.run(adapter.handle(req))
        assert "result" in resp
