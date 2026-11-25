#!/usr/bin/env python3
"""FangBridge Memory Auto-Extractor — L0→L1→L2 automatic trigger on every 5 stores."""
import json, sys, os, time, urllib.request, subprocess

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
OLLAMA_URL = "http://localhost:11434/api/generate"
BASE = os.path.expanduser("~/.deepseek/mcp-servers")

def auto_extract() -> dict:
    """Check L0 count, if >=5 new entries since last extraction, run L0→L1."""
    from fangbridge.core.memory_tiers import get_tiered_memory
    mem = get_tiered_memory()
    
    stats_before = mem.stats()
    l0_count = stats_before["l0_raw"]
    
    # Check last extraction marker
    marker_file = os.path.expanduser("~/.deepseek/data/.last_extraction")
    last_count = 0
    if os.path.exists(marker_file):
        with open(marker_file) as f:
            last_count = int(f.read().strip())
    
    new_since_last = l0_count - last_count
    extracted = 0
    
    if new_since_last >= 5:
        # Get recent L0 entries
        entries = mem.get_l0(limit=new_since_last)
        
        for entry in entries:
            text = str(entry)[:300]
            try:
                prompt = f"Extract 1-3 atomic facts from this. Reply with bullet points:\n{text}"
                data = json.dumps({"model":"gemma3:1b","prompt":prompt,"stream":False}).encode()
                req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req, timeout=90) as r:
                    facts = json.loads(r.read()).get("response","")
                    if facts:
                        mem.store_l0(f"[auto-fact] {facts[:300]}", agent="ollama_extractor")
                        extracted += 1
            except: pass
        
        # Update marker
        with open(marker_file, 'w') as f:
            f.write(str(l0_count))
    
    # Also check L1→L2 (every 20 L1 entries)
    l1_count = stats_before.get("l1_atomic", 0)
    marker_l2 = os.path.expanduser("~/.deepseek/data/.last_l2_extraction")
    last_l2 = 0
    if os.path.exists(marker_l2):
        with open(marker_l2) as f:
            last_l2 = int(f.read().strip())
    
    if l1_count - last_l2 >= 10:
        l1_entries = mem.search_l1("", limit=10) if hasattr(mem, 'search_l1') else []
        if l1_entries:
            text = "\n".join([str(e)[:100] for e in l1_entries[:10]])
            try:
                prompt = f"Create a short scenario summary from these facts:\n{text}"
                data = json.dumps({"model":"gemma3:1b","prompt":prompt,"stream":False}).encode()
                req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req, timeout=90) as r:
                    scenario = json.loads(r.read()).get("response","")
                    if scenario:
                        mem.store_l0(f"[auto-scenario] {scenario[:300]}", agent="ollama_extractor")
            except: pass
        
        with open(marker_l2, 'w') as f:
            f.write(str(l1_count))
    
    return {
        "l0_total": l0_count,
        "new_since_last": new_since_last,
        "facts_extracted": extracted,
        "l1_total": mem.stats().get("l1_atomic", 0),
        "token_cost": 0,
    }

def cross_provider_cache(prompt: str, response: str, provider: str) -> dict:
    """Store response in cache for cross-provider reuse."""
    try:
        from fangbridge.core.semantic_cache import get_cache
        cache = get_cache()
        cache.set(f"[{provider}] {prompt[:100]}", response)
        return {"cached": True, "provider": provider}
    except Exception as e:
        return {"error": str(e)}

def handle(req: dict) -> dict:
    method = req.get("method","")
    params = req.get("params",{})
    rid = req.get("id",1)
    
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"auto_extract","description":"Auto-extract facts from L0→L1 every 5 entries, and L1→L2 every 10. Uses Ollama locally (0 token).",
             "inputSchema":{"type":"object","properties":{}}},
            {"name":"cross_cache","description":"Store LLM response in semantic cache for cross-provider reuse",
             "inputSchema":{"type":"object","properties":{
                 "prompt":{"type":"string"},"response":{"type":"string"},"provider":{"type":"string"}
             },"required":["prompt","response","provider"]}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name","")
        args = params.get("arguments",{})
        if name == "auto_extract":
            result = auto_extract()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
        if name == "cross_cache":
            result = cross_provider_cache(args["prompt"], args["response"], args["provider"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
    
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
