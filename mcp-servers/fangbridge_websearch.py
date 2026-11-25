#!/usr/bin/env python3
"""FangBridge Web Search — DuckDuckGo gratuita, no API key. MCP #117."""
import json, sys

def search(query, max_results=5):
    try:
        try:
            from ddgs import DDGS  # nuovo nome del pacchetto (2026)
        except ImportError:
            from duckduckgo_search import DDGS  # fallback vecchio nome
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({"title": r.get("title",""), "snippet": r.get("body","")[:200], "url": r.get("href","")})
        return {"query": query, "results": results, "count": len(results)}
    except ImportError:
        return {"error": "pip install ddgs"}
    except Exception as e:
        return {"error": str(e)[:200]}

def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"ddg_search","description":"Search the web via DuckDuckGo (free, no API key). Alternative to native web_search.",
             "inputSchema":{"type":"object","properties":{"query":{"type":"string"},"max_results":{"type":"integer"}},"required":["query"]}}
        ]}}
    if m=="tools/call" and p.get("name") in ("ddg_search","web_search"):
        r=search(p.get("arguments",{}).get("query",""), p.get("arguments",{}).get("max_results",5))
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
