"""MCP Adapter final coverage push."""
import sys, os, json, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.protocols.mcp_adapter import MCPAdapter

class TestMCPFinal:
    def test_multiple_tools(self):
        async def tool_a(): return {"a": 1}
        async def tool_b(): return {"b": 2}
        adapter = MCPAdapter("multi", {"a": tool_a, "b": tool_b})
        # tools/list
        resp = asyncio.run(adapter.handle({"jsonrpc":"2.0","id":1,"method":"tools/list"}))
        assert len(resp["result"]["tools"]) == 2
    
    def test_tool_call_with_args(self):
        async def echo(msg=""): return {"echo": msg}
        adapter = MCPAdapter("echo_srv", {"echo": echo})
        resp = asyncio.run(adapter.handle({
            "jsonrpc":"2.0","id":1,"method":"tools/call",
            "params":{"name":"echo","arguments":{"msg":"hello"}}}))
        data = json.loads(resp["result"]["content"][0]["text"])
        assert data["echo"] == "hello"
    
    def test_adapter_name(self):
        adapter = MCPAdapter("my_server", {})
        assert adapter.name == "my_server"
