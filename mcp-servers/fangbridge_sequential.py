# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Sequential MCP — runs chains + compaction."""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.patterns.sequential import standard_chain
from fangbridge.utils.compaction import ContextCompactor


def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "sequential_run", "description": "Run a sequential chain on a query",
             "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
            {"name": "compact_history", "description": "Compress conversation history",
             "inputSchema": {"type": "object", "properties": {"messages": {"type": "array"}, "keep_last": {"type": "integer", "default": 3}}, "required": ["messages"]}},
        ]}}

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})

        if name == "sequential_run":
            chain = standard_chain()  # Fase 30: was empty SequentialChain, history always []
            result = asyncio.run(chain.run(args.get("query", "")))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(result.to_dict())}]}}

        if name == "compact_history":
            compactor = ContextCompactor(keep_last=args.get("keep_last", 3))
            result = compactor.compact(args["messages"])
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps({"compacted": len(result), "messages": result})}]}}

    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown: {method}/{name if method=='tools/call' else ''}"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
