# mypy: ignore-errors
#!/usr/bin/env python3
"""Thin MCP wrapper for Memory module."""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.memory import get_memory

memory = get_memory()

def handle(req):
    m = req.get("method", ""); rid = req.get("id", 0)
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "memory_store", "description": "Store", "inputSchema": {"type": "object", "properties": {"content": {"type": "string"}}, "required": ["content"]}},
            {"name": "memory_search", "description": "Search", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
            {"name": "memory_stats", "description": "Stats", "inputSchema": {"type": "object"}},
        ]}}
    elif m == "tools/call":
        p = req.get("params", {}); t = p.get("name", ""); a = p.get("arguments", {})
        if t == "memory_store":
            r = asyncio.run(memory.store(a.get("content", "")))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps({"stored": str(r)})}]}}
        elif t == "memory_search":
            r = asyncio.run(memory.search(a.get("query", "")))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(r)}]}}
        elif t == "memory_stats":
            r = asyncio.run(memory.stats())
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(r)}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Not found"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
