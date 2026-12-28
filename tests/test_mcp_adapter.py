"""Tests for MCP Adapter module."""
import sys, os, json, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.protocols.mcp_adapter import MCPAdapter

class TestMCPAdapter:
    def test_tools_list(self):
        async def fake_handler(**kwargs):
            return {"result": "ok"}
        
        adapter = MCPAdapter("test", {"test_tool": fake_handler})
        req = {"jsonrpc":"2.0", "id":1, "method":"tools/list", "params":{}}
        resp = asyncio.run(adapter.handle(req))
        assert "result" in resp
        assert len(resp["result"]["tools"]) == 1
    
    def test_tools_call(self):
        async def fake_handler(**kwargs):
            return {"data": "hello"}
        
        adapter = MCPAdapter("test", {"greet": fake_handler})
        req = {"jsonrpc":"2.0", "id":1, "method":"tools/call", 
               "params":{"name":"greet", "arguments":{"name":"world"}}}
        resp = asyncio.run(adapter.handle(req))
        assert "result" in resp
    
    def test_unknown_tool(self):
        adapter = MCPAdapter("test", {})
        req = {"jsonrpc":"2.0", "id":1, "method":"tools/call",
               "params":{"name":"nonexistent", "arguments":{}}}
        resp = asyncio.run(adapter.handle(req))
        assert "error" in resp
    
    def test_handler_error(self):
        async def broken_handler(**kwargs):
            raise ValueError("simulated error")
        
        adapter = MCPAdapter("test", {"broken": broken_handler})
        req = {"jsonrpc":"2.0", "id":1, "method":"tools/call",
               "params":{"name":"broken", "arguments":{}}}
        resp = asyncio.run(adapter.handle(req))
        assert "error" in resp
