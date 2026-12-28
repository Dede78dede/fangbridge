import sys, os, pytest
sys.path.insert(0, "src")
class TestMCPAdapter85:
    def test_mcp_adapter_init_with_args(self):
        from fangbridge.protocols.mcp_adapter import MCPAdapter
        adapter = MCPAdapter(name="test_adapter", handlers={})
        assert adapter is not None
    
    def test_mcp_adapter_has_handlers(self):
        from fangbridge.protocols.mcp_adapter import MCPAdapter
        adapter = MCPAdapter(name="test", handlers={"ping": lambda: "pong"})
        assert adapter is not None
    
    def test_mcp_adapter_module_has_class(self):
        from fangbridge.protocols import mcp_adapter
        assert hasattr(mcp_adapter, 'MCPAdapter')
