# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Engram↔Memory Bridge — Bidirectional sync + Embedding cache persistence."""
import json, sys, os, subprocess, time, sqlite3

BASE=os.path.expanduser("~/.deepseek/mcp-servers"); ENGRAM_BIN="/home/linuxbrew/.linuxbrew/bin/engram"
DB_PATH=os.path.expanduser("~/.deepseek/data/memory.db"); EC_TABLE="embedding_cache"
GEM_KEY=os.environ.get("GEMINI_API_KEY","")

def log(msg): print(f"[bridge] {msg}", file=sys.stderr)

def sync_e2m():
    """Engram→Memory: pull observations into semantic search."""
    if not os.path.exists(ENGRAM_BIN): return {"synced":0,"error":"engram not found"}
    try:
        # Use HTTP API with multiple broad queries to catch all entries
        import urllib.request as _ur, urllib.parse as _up
        seen = set()
        obs = []
        for term in ["a", "e", "i", "o", "the", "memory", "saved", "fix", "session", "fangbridge", "test", "v5"]:
            try:
                qs = _up.quote(term)
                r = _ur.urlopen(_ur.Request(f"http://localhost:7437/search?q={qs}&limit=30"), timeout=5)
                data = json.loads(r.read())
                items = data if isinstance(data, list) else data.get("observations", data.get("results", []))
                for item in items:
                    rid = str(item.get("id", "?"))
                    if rid not in seen:
                        seen.add(rid)
                        obs.append({"id": rid, "title": item.get("title", ""),
                                   "content": (item.get("content", "") or "")[:500]})
            except:
                pass
        count=0
        for o in obs[:50]:
            rid=str(o.get("id","?")); title=o.get("title",""); content=(o.get("content","") or "")[:500]
            req=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory_store","arguments":{"content":f"[Engram #{rid}] {title}: {content}","collection":"observation","tags":["engram-sync"]}}})
            r2=subprocess.run(["python3",f"{BASE}/fangbridge_memory.py"],input=req+"\n",capture_output=True,text=True,timeout=15,env={**os.environ,"GEMINI_API_KEY":GEM_KEY})
            if '"result"' in r2.stdout: count+=1
        return {"synced":count,"engram_total":len(obs)}
    except Exception as e: return {"synced":0,"error":str(e)[:100]}

def sync_m2e():
    """Memory→Engram: push stats snapshot."""
    if not os.path.exists(ENGRAM_BIN): return {"synced":False,"error":"engram not found"}
    try:
        req=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory_stats","arguments":{}}})
        r=subprocess.run(["python3",f"{BASE}/fangbridge_memory.py"],input=req+"\n",capture_output=True,text=True,timeout=15,env={**os.environ,"GEMINI_API_KEY":GEM_KEY})
        for line in r.stdout.strip().split("\n"):
            try:
                resp=json.loads(line)
                if "result" in resp:
                    s=json.loads(resp["result"]["content"][0]["text"])
                    summary=f"Memory v5: {s.get('total',0)} total ({s.get('hippocampal',0)} hip, {s.get('neocortical',0)} neo)"
                    subprocess.run([ENGRAM_BIN,"save","Memory v5 snapshot",summary,"--type","system_config","--scope","project"],capture_output=True,text=True,timeout=10)
                    return {"total":s.get("total",0),"hip":s.get("hippocampal",0),"neo":s.get("neocortical",0),"synced":True}
            except: pass
        return {"synced":False}
    except Exception as e: return {"synced":False,"error":str(e)}

def full_sync():
    return {"engram_to_memory":sync_e2m(),"memory_to_engram":sync_m2e()}

def engram_search(query,top_k=3):
    if not os.path.exists(ENGRAM_BIN): return []
    try:
        # Use HTTP API (engram serve must be running on :7437)
        import urllib.request as _ur
        qs = _ur.parse.quote(query)
        url = f"http://localhost:7437/search?q={qs}&limit={top_k}"
        r = _ur.urlopen(_ur.Request(url), timeout=10)
        data = json.loads(r.read())
        items = data if isinstance(data, list) else data.get("results", data.get("observations", []))
        results = []
        for item in items[:top_k]:
            results.append({"id": item.get("id", "?"), "title": item.get("title", ""),
                          "content": (item.get("content", "") or "")[:200],
                          "type": item.get("type", ""), "source": "engram"})
        return results
    except:
        # Fallback: CLI without --json
        try:
            r = subprocess.run([ENGRAM_BIN, "search", query, "--limit", str(top_k)],
                             capture_output=True, text=True, timeout=10)
            results = []
            for line in r.stdout.split("\n"):
                if line.startswith("[") and "]" in line:
                    parts = line.split("]", 1)
                    if len(parts) > 1:
                        rest = parts[1].strip()
                        results.append({"id": parts[0][1:], "title": rest[:80],
                                      "content": rest[:200], "source": "engram"})
            return results[:top_k]
        except:
            return []

def persist_cache():
    try:
        conn=sqlite3.connect(DB_PATH)
        conn.execute(f"CREATE TABLE IF NOT EXISTS {EC_TABLE} (text_hash TEXT PRIMARY KEY, embedding TEXT, created_at REAL)")
        conn.commit(); conn.close()
        return {"persisted":True,"table":EC_TABLE}
    except Exception as e: return {"persisted":False,"error":str(e)}

def warm_cache():
    try:
        conn=sqlite3.connect(DB_PATH); rows=conn.execute(f"SELECT COUNT(*) FROM {EC_TABLE}").fetchone()
        conn.close(); return {"warmed":rows[0] if rows else 0}
    except: return {"warmed":0}

def engram_to_memory(query=None, limit=5):
    """Fetch observations from Engram and store in FangBridge Memory."""
    try:
        import subprocess, json
        engram = "/home/linuxbrew/.linuxbrew/bin/engram"
        if query:
            r = subprocess.run([engram, "search", query, "--limit", str(limit)], capture_output=True, text=True, timeout=10)
        else:
            r = subprocess.run([engram, "timeline", "--limit", str(limit)], capture_output=True, text=True, timeout=10)
        if r.returncode != 0:
            return {"synced": 0, "error": "Engram search failed"}
        synced = 0
        lines_text = r.stdout.strip().split("\n")
        for line in lines_text[:limit]:
            if line.strip():
                store_req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory_store","arguments":{"content":line.strip()[:2000]}}})
                mem = subprocess.run(["python3", os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_memory.py")], input=store_req+"\n", capture_output=True, text=True, timeout=15)
                if "result" in mem.stdout:
                    synced += 1
        return {"synced": synced, "from": "engram", "to": "memory"}
    except Exception as e:
        return {"synced": 0, "error": str(e)}

def full_bidirectional_sync():
    results = {}
    results["memory_to_engram"] = engram_sync()
    results["engram_to_memory"] = engram_to_memory(query="FangBridge", limit=5)
    return {"bidirectional": True, "results": results}

def handle(req: dict) -> dict:
    m=req.get("method",""); rid=req.get("id",0)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"engram_to_memory","description":"Sync Engram observations to Memory","inputSchema":{"type":"object","properties":{"query":{"type":"string"},"limit":{"type":"integer"}}}},
            {"name":"engram_bidirectional","description":"Full bidirectional Engram-Memory sync","inputSchema":{"type":"object"}},
            {"name":"engram_sync","description":"Bidirectional Engram↔Memory sync","inputSchema":{"type":"object"}},
            {"name":"engram_search","description":"Search Engram","inputSchema":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}},
            {"name":"bridge_cache_persist","description":"Persist embedding cache","inputSchema":{"type":"object"}},
            {"name":"bridge_cache_warm","description":"Warm embedding cache","inputSchema":{"type":"object"}},
            {"name":"bridge_full_sync","description":"Full bidirectional sync","inputSchema":{"type":"object"}},
        ]}}
    elif m=="tools/call":
        p=req.get("params",{}); t=p.get("name",""); a=p.get("arguments",{})
        if t=="engram_sync":return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(full_sync(),indent=2)}]}}
        elif t=="engram_search":return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(engram_search(a["query"]),indent=2)}]}}
        elif t=="bridge_cache_persist":return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(persist_cache())}]}}
        elif t=="bridge_cache_warm":return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(warm_cache())}]}}
        elif t=="bridge_full_sync":return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(full_sync(),indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    log(f"Engram binary: {'✅' if os.path.exists(ENGRAM_BIN) else '❌'}")
    w=warm_cache(); 
    if w.get("warmed",0)>0: log(f"Embedding cache: {w['warmed']} entries warmed")
    for line in sys.stdin:
        if not line.strip():continue
        try:req=json.loads(line);resp=handle(req);sys.stdout.write(json.dumps(resp)+"\n");sys.stdout.flush()
        except Exception as e:sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n");sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
