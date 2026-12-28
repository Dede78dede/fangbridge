# mypy: ignore-errors
#!/usr/bin/env python3
"""Thin MCP wrapper for Router module."""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.router import get_router

router = get_router()

def handle(req):
    m = req.get("method", ""); rid = req.get("id", 0)
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "classify", "description": "Classify intent", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
            {"name": "compare", "description": "Compare queries", "inputSchema": {"type": "object", "properties": {"q1": {"type": "string"}, "q2": {"type": "string"}}, "required": ["q1", "q2"]}},
        ]}}
    elif m == "tools/call":
        p = req.get("params", {}); t = p.get("name", ""); a = p.get("arguments", {})
        if t == "classify":
            r = asyncio.run(router.classify(a.get("query", "")))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(r)}]}}
        elif t == "compare":
            r = asyncio.run(router.compare(a.get("q1", ""), a.get("q2", "")))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(r)}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Not found"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
