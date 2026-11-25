#!/usr/bin/env python3
"""FangBridge Unified Memory Search — queries FB tiers + OpenFang + Engram in parallel."""
import json, sys, os, time, urllib.request, subprocess, asyncio, concurrent.futures
from typing import Any

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
BASE = os.path.expanduser("~/.deepseek/mcp-servers")
OPENFANG_URL = "http://127.0.0.1:50051/mcp"
ENGRAM_BIN = "/home/linuxbrew/.linuxbrew/bin/engram"
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")

def query_fangbridge_memory(query: str, top_k: int = 5) -> list[dict]:
    """Query FangBridge tiered memory."""
    try:
        # Via MCP stdio call
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":"memory_search","arguments":{"query":query}}})
        r = subprocess.run(["python3", f"{BASE}/fangbridge_memory.py"],
                          input=req+"\n", capture_output=True, text=True, timeout=15,
                          env={**os.environ, "GEMINI_API_KEY": GEM_KEY})
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    data = json.loads(resp["result"]["content"][0]["text"])
                    return data[:top_k] if isinstance(data, list) else []
            except: pass
    except Exception:
        pass
    return []

def query_openfang_memory(query: str, top_k: int = 5) -> list[dict]:
    """Query OpenFang memory via HTTP bridge."""
    try:
        req_body = {"jsonrpc":"2.0","id":1,"method":"tools/call",
                    "params":{"name":"memory_search","arguments":{"query":query}}}
        data = json.dumps(req_body).encode()
        request = urllib.request.Request(OPENFANG_URL, data=data,
                                        headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(request, timeout=10) as r:
            resp = json.loads(r.read())
            if "result" in resp:
                inner = json.loads(resp["result"]["content"][0]["text"])
                return inner[:top_k] if isinstance(inner, list) else []
    except Exception:
        pass
    return []

def query_engram(query: str, top_k: int = 5) -> list[dict]:
    """Query Engram memory."""
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":"engram_search","arguments":{"query":query}}})
        r = subprocess.run(["python3", f"{BASE}/fangbridge_engram_bridge.py"],
                          input=req+"\n", capture_output=True, text=True, timeout=15)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    data = json.loads(resp["result"]["content"][0]["text"])
                    return data[:top_k] if isinstance(data, list) else []
            except: pass
    except Exception:
        pass
    return []

def unified_memory_search(query: str, top_k: int = 10) -> dict:
    """Query all memory sources in parallel and merge results."""
    results: dict[str, list[dict]] = {}
    start = time.time()
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(query_fangbridge_memory, query, top_k): "fangbridge",
            executor.submit(query_openfang_memory, query, top_k): "openfang",
            executor.submit(query_engram, query, top_k): "engram",
        }
        for future in concurrent.futures.as_completed(futures):
            source = futures[future]
            try:
                results[source] = future.result()
            except Exception:
                results[source] = []
    
    # Merge and rank: FB first, then OF, then Engram
    merged = []
    for source in ["fangbridge", "openfang", "engram"]:
        for item in results.get(source, []):
            item["_source"] = source
            merged.append(item)
    
    return {
        "query": query,
        "total": len(merged),
        "by_source": {k: len(v) for k, v in results.items()},
        "results": merged[:top_k * 3],
        "elapsed_ms": int((time.time() - start) * 1000),
    }

def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)
    
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"unified_memory_search","description":"Search all memory sources in parallel: FangBridge tiers + OpenFang + Engram. Returns merged results ranked by relevance.",
             "inputSchema":{"type":"object","properties":{"query":{"type":"string"},"top_k":{"type":"integer","default":10}},"required":["query"]}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name","")
        args = params.get("arguments",{})
        if name == "unified_memory_search":
            result = unified_memory_search(args["query"], args.get("top_k", 10))
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
    
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
