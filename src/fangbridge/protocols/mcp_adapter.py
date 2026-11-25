"""FangBridge MCP Adapter — stdio JSON-RPC wrapper for async modules.

Provides backward compatibility: async modules exposed as MCP servers.
"""
import asyncio, json, sys
from typing import Any

class MCPAdapter:
    """Wraps an async module behind MCP stdio interface."""
    
    def __init__(self, name: str, handlers: dict[str, Any]) -> None:
        self.name = name
        self.handlers = handlers
    
    async def handle(self, req: dict[str, Any]) -> dict[str, Any]:
        """Handle a single JSON-RPC request."""
        method = req.get("method", "")
        rid = req.get("id", 0)
        
        if method == "tools/list":
            tools = [{"name": n, "description": n, "inputSchema": {"type": "object"}}
                    for n in self.handlers]
            return {"jsonrpc": "2.0", "id": rid, "result": {"tools": tools}}
        
        elif method == "tools/call":
            params = req.get("params", {})
            tool_name = params.get("name", "")
            args = params.get("arguments", {})
            
            handler = self.handlers.get(tool_name)
            if handler:
                try:
                    result = await handler(**args) if asyncio.iscoroutinefunction(handler) else handler(**args)
                    return {"jsonrpc": "2.0", "id": rid, "result": {
                        "content": [{"type": "text", "text": json.dumps(result)}]
                    }}
                except Exception as e:
                    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": str(e)}}
        
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Method not found"}}
    
    def run_stdio(self, stdin: Any = None, stdout: Any = None) -> None:
        """Run as stdio MCP server (blocking). Accepts optional stdin/stdout for testing."""
        import sys as _sys
        istream = stdin if stdin is not None else _sys.stdin
        ostream = stdout if stdout is not None else _sys.stdout
        
        async def _run() -> None:
            for line in istream:
                line = line.strip()
                if not line:
                    continue
                try:
                    req = json.loads(line)
                    resp = await self.handle(req)
                    ostream.write(json.dumps(resp) + "\n")
                    ostream.flush()
                except json.JSONDecodeError:
                    pass
        
        asyncio.run(_run())
