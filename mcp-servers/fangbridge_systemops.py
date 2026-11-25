# mypy: ignore-errors
#!/usr/bin/env python3
"""Thin MCP wrapper for fangbridge.agents.system_ops."""
import json, sys, os
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.system_ops import SystemOps

def handle(req):
    m = req.get("method", ""); rid = req.get("id", 0)
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": "sys_health", "description": "System health check", "inputSchema": {"type": "object", "properties": {}, "required": []}}, {"name": "sys_predictive", "description": "Predictive system scan", "inputSchema": {"type": "object", "properties": {}, "required": []}}]}}
    elif m == "tools/call":
        p = req.get("params", {}); t = p.get("name", ""); a = p.get("arguments", {})
        if t == "sys_health": r = SystemOps(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(str(r))}]}}
        if t == "sys_predictive": r = SystemOps(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(str(r))}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Not found"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
