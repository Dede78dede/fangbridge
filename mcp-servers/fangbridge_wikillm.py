# mypy: ignore-errors
#!/usr/bin/env python3
import json, sys, os
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.wikillm import WikiLLM

_wiki = WikiLLM()

def handle(req):
    m = req.get("method", ""); rid = req.get("id", 0)
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"wiki_search","description":"Search WikiLLM knowledge","inputSchema":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}},
            {"name":"wiki_list","description":"List WikiLLM entries","inputSchema":{"type":"object"}},
        ]}}
    elif m == "tools/call":
        p = req.get("params", {}); t = p.get("name", ""); a = p.get("arguments", {})
        if t == "wiki_search":
            r = _wiki.search(a.get("query", ""))
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        if t == "wiki_list":
            r = _wiki.list_all()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
