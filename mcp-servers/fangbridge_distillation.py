# mypy: ignore-errors
#!/usr/bin/env python3
"""MCP server: distillation expert-to-learner chain (see docs/CLASSIFICA-99-SERVER.md)."""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.patterns.distillation import DistillationChain


def handle(req):
    m = req.get("method", ""); rid = req.get("id", 0)
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"distill_run","description":"Run Distillation Expert->Learner","inputSchema":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}},
        ]}}
    elif m == "tools/call":
        p = req.get("params", {}); t = p.get("name", ""); a = p.get("arguments", {})
        if t == "distill_run":
            chain = DistillationChain()
            r = asyncio.run(chain.run(a.get("query", "")))
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
