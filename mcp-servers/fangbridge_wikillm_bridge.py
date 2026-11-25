# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge WikiLLM MCP — knowledge base search and management."""
import json, sys, os
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.wikillm import WikiLLM

def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)
    
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "wiki_search", "description": "Search WikiLLM knowledge", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
            {"name": "wiki_list", "description": "List WikiLLM entries", "inputSchema": {"type": "object"}},
            {"name": "wiki_create", "description": "Create a WikiLLM entry", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}}, "required": ["title", "content"]}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        wiki = WikiLLM()
        
        if name == "wiki_search":
            results = wiki.search(args.get("query", ""))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(results)}]}}
        
        if name == "wiki_list":
            entries = wiki.list_all()
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(entries)}]}}
        
        if name == "wiki_create":
            wiki.create(args["title"], args["content"])
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps({"created": args["title"]})}]}}
    
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown: {method}"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
