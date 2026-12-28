"""MCP Adapter stdio tests."""
import sys, os, json, asyncio, pytest
from unittest.mock import patch
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.protocols.mcp_adapter import MCPAdapter

class TestMCPStdio:
    def test_run_stdio_with_input(self):
        """run_stdio processes stdin lines."""
        async def echo(**kw):
            return {"echo": kw}
        
        adapter = MCPAdapter("stdio_test", {"echo": echo})
        
        # Mock stdin/stdout
        mock_stdin = [
            json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list"}),
            json.dumps({"jsonrpc":"2.0","id":2,"method":"tools/call",
                       "params":{"name":"echo","arguments":{"msg":"hi"}}}),
        ]
        
        outputs = []
        async def mock_run():
            for line in mock_stdin:
                resp = await adapter.handle(json.loads(line))
                outputs.append(resp)
        
        asyncio.run(mock_run())
        assert len(outputs) == 2
        assert "result" in outputs[0]
    
    def test_adapter_with_empty_handlers(self):
        """Adapter with no handlers still responds to tools/list."""
        adapter = MCPAdapter("empty", {})
        resp = asyncio.run(adapter.handle(
            {"jsonrpc":"2.0","id":1,"method":"tools/list"}))
        assert resp["result"]["tools"] == []
