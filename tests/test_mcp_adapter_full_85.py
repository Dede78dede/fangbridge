import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestMCPAdapterFull85:
    def test_mcp_adapter_name(self):
        from fangbridge.protocols.mcp_adapter import MCPAdapter
        a = MCPAdapter(name="test85", handlers={})
        assert a.name == "test85"
    
    def test_mcp_adapter_handlers(self):
        from fangbridge.protocols.mcp_adapter import MCPAdapter
        a = MCPAdapter(name="test", handlers={"ping": lambda: "pong"})
        assert "ping" in a.handlers
    
    def test_mcp_adapter_handle_returns_jsonrpc(self):
        from fangbridge.protocols.mcp_adapter import MCPAdapter
        a = MCPAdapter(name="test", handlers={})
        result = asyncio.run(a.handle({"method": "ping", "params": {}}))
        assert isinstance(result, dict)
        assert "jsonrpc" in result
    
    def test_mcp_adapter_type(self):
        from fangbridge.protocols.mcp_adapter import MCPAdapter
        a = MCPAdapter(name="test", handlers={})
        assert isinstance(a, MCPAdapter)
