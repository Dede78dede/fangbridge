# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Plugin Manager MCP — discover and call external plugins."""
import json, sys, os
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.plugin_manager import get_plugin_manager

def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)
    
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "plugin_list", "description": "List all registered plugins"},
            {"name": "plugin_call", "description": "Call a tool on a plugin",
             "inputSchema": {"type": "object", "properties": {
                 "plugin": {"type": "string"}, "tool": {"type": "string"},
                 "args": {"type": "object"}}, "required": ["plugin", "tool"]}},
            {"name": "plugin_register", "description": "Register a new plugin",
             "inputSchema": {"type": "object", "properties": {
                 "name": {"type": "string"}, "path": {"type": "string"},
                 "tools": {"type": "array"}}, "required": ["name", "path"]}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        pm = get_plugin_manager()
        
        if name == "plugin_list":
            plugins = pm.list_plugins()
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(plugins)}]}}
        
        if name == "plugin_call":
            result = pm.call(args.get("plugin", ""), args.get("tool", ""), args.get("args", {}))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(result)}]}}
        
        if name == "plugin_register":
            tools = args.get("tools", [])
            pm.register(args["name"], args["path"], tools)
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps({"registered": args["name"]})}]}}
    
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown method: {method}"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
