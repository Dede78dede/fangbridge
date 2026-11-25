# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge MCP Base Class — Eliminates JSON-RPC boilerplate (40+ lines per server)."""
import json, sys, traceback

class MCPBase:
    """Define tool_* methods → they become MCP tools automatically."""
    def __init__(self):
        self._tools = {}
        for name in dir(self):
            if name.startswith("tool_"):
                self._tools[name[5:]] = getattr(self, name)
    def _tools_list(self):
        tools = [{"name": n, "description": (f.__doc__ or n)[:100].strip(), "inputSchema": {"type": "object"}} for n, f in self._tools.items()]
        return {"jsonrpc": "2.0", "result": {"tools": tools}}
    def _tools_call(self, params):
        tname = params.get("name", ""); args = params.get("arguments", {})
        if tname not in self._tools: return self._err(-32601, f"Unknown: {tname}")
        try:
            r = self._tools[tname](**args)
            return {"jsonrpc": "2.0", "result": {"content": [{"type": "text", "text": json.dumps(r, default=str)}]}}
        except TypeError as e: return self._err(-32602, f"Invalid params: {e}")
        except Exception as e: return self._err(-32000, f"{e}")
    def _err(self, code, msg): return {"jsonrpc": "2.0", "error": {"code": code, "message": str(msg)}}
    def handle(self, req):
        m = req.get("method", ""); rid = req.get("id", 0)
        if m == "initialize":
            ver = req.get("params", {}).get("protocolVersion", "2025-11-25")
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "protocolVersion": ver,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": type(self).__name__, "version": "1.0"}}}
        if m.startswith("notifications/"):
            return None  # le notifiche non prevedono risposta
        try:
            r = self._tools_list() if m == "tools/list" else self._tools_call(req.get("params", {})) if m == "tools/call" else self._err(-32601, "Not found")
            r["id"] = rid; return r
        except Exception as e: return self._err(-32601, str(e))
    def run(self):
        for line in sys.stdin:
            if not line.strip(): continue
            try:
                req = json.loads(line); resp = self.handle(req)
                if resp is None: continue
                sys.stdout.write(json.dumps(resp, default=str) + "\n"); sys.stdout.flush()
            except Exception as e: sys.stdout.write(json.dumps(self._err(-32700, str(e))) + "\n"); sys.stdout.flush()

# Example
if __name__ == "__main__":
    class Example(MCPBase):
        def tool_hello(self, name="world"): "Say hello"; return {"greeting": f"Hello {name}!"}
        def tool_ping(self): "Check alive"; return {"pong": True}
    Example().run()
