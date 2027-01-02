"""Tests for MCP Adapter module."""
import sys, json, asyncio, pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.protocols.mcp_adapter import MCPAdapter


def _assert_envelope(response, expected_id=1, expected_member=None):
    assert isinstance(response, dict)
    assert response.get("jsonrpc") == "2.0"
    assert response.get("id") == expected_id
    assert ("result" in response) != ("error" in response)
    if expected_member is not None:
        assert expected_member in response
    return response


class TestMCPAdapter:
    def test_tools_list(self):
        async def fake_handler(**kwargs):
            return {"result": "ok"}
        
        adapter = MCPAdapter("test", {"test_tool": fake_handler})
        req = {"jsonrpc":"2.0", "id":1, "method":"tools/list", "params":{}}
        resp = _assert_envelope(asyncio.run(adapter.handle(req)), expected_member="result")
        assert resp["result"]["tools"] == [{
            "name": "test_tool",
            "description": "test_tool",
            "inputSchema": {"type": "object", "properties": {}},
        }]
    
    def test_tools_call(self):
        async def fake_handler(**kwargs):
            return {"data": "hello"}
        
        adapter = MCPAdapter("test", {"greet": fake_handler})
        req = {"jsonrpc":"2.0", "id":1, "method":"tools/call", 
               "params":{"name":"greet", "arguments":{"name":"world"}}}
        resp = _assert_envelope(asyncio.run(adapter.handle(req)), expected_member="result")
        assert resp["result"].get("isError") is not True
        assert json.loads(resp["result"]["content"][0]["text"]) == {"data": "hello"}
    
    def test_unknown_tool(self):
        adapter = MCPAdapter("test", {})
        req = {"jsonrpc":"2.0", "id":1, "method":"tools/call",
               "params":{"name":"nonexistent", "arguments":{}}}
        resp = _assert_envelope(asyncio.run(adapter.handle(req)), expected_member="error")
        assert resp["error"] == {"code": -32602, "message": "Unknown tool: nonexistent"}

    def test_invalid_call_params_are_jsonrpc_errors(self):
        adapter = MCPAdapter("test", {})
        invalid_requests = [
            {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": []},
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {"name": "missing", "arguments": []},
            },
        ]
        for request in invalid_requests:
            response = _assert_envelope(
                asyncio.run(adapter.handle(request)),
                expected_id=request["id"],
                expected_member="error",
            )
            assert response["error"]["code"] == -32602
            assert response["error"]["message"] == "Invalid params"
    
    def test_handler_error(self):
        async def broken_handler(**kwargs):
            raise ValueError("simulated error")
        
        adapter = MCPAdapter("test", {"broken": broken_handler})
        req = {"jsonrpc":"2.0", "id":1, "method":"tools/call",
               "params":{"name":"broken", "arguments":{}}}
        resp = _assert_envelope(asyncio.run(adapter.handle(req)), expected_member="result")
        assert resp["result"]["isError"] is True
        content = json.loads(resp["result"]["content"][0]["text"])
        assert content == {"error": "simulated error"}
