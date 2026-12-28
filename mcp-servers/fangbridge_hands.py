# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge LLM Gateway v10 — Streaming Reactivated.
Streaming for simple queries (non-ensemble). Ensemble stays sync.
"""
import asyncio
import json
import os
import subprocess
import sys
import threading  # Core always needed
import time
from collections import OrderedDict
from datetime import datetime


def log(msg): print(f"[gateway] {msg}", file=sys.stderr)
def is_online():
    for u in ["https://api.deepseek.com","https://openrouter.ai","https://1.1.1.1"]:
        try: _urllib()[0].urlopen(u,timeout=2); return True
        except _urllib()[1].HTTPError: return True
        except (_urllib()[1].URLError, OSError, ValueError): pass
    return False

# Lazy imports (RAM optimization)
def _urllib(): import urllib.request; import urllib.error; return (urllib.request, urllib.error)
def _hashlib(): import hashlib; return hashlib
def _re(): import re; return re
def _asyncio(): import asyncio; return asyncio
def _concurrent(): import concurrent.futures; return concurrent.futures
def _subprocess(): import subprocess; return subprocess

def _meminfo():
    out={}
    try:
        with open('/proc/meminfo') as f:
            for line in f:
                k,_,rest=line.partition(':')
                parts=rest.split()
                if parts and parts[0].isdigit(): out[k]=int(parts[0])
    except OSError: pass
    return out

def _ram_text():
    m=_meminfo(); total=m.get('MemTotal',0)//1024; avail=m.get('MemAvailable',0)//1024
    return f"{total-avail}/{total}Mi" if total else "n/a"


PROVIDERS = {
    "deepseek":{"url":"https://api.deepseek.com/beta/chat/completions","key":os.environ.get("DEEPSEEK_API_KEY",""),"model":"deepseek-chat","json":True,"pri":1,"free":False},
    "groq":{"url":"https://api.groq.com/openai/v1/chat/completions","key":os.environ.get("GROQ_API_KEY",""),"model":"llama-3.3-70b-versatile","json":True,"pri":2,"free":True},
    "gemini-pro":{"url":"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro","key":os.environ.get("GEMINI_API_KEY",""),"model":"gemini-2.5-pro","json":True,"pri":1,"free":True,"max_tokens":8192},
        "gemini":{"url":"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent","key":os.environ.get("GEMINI_API_KEY",""),"model":"gemini-2.5-flash","json":False,"pri":3,"free":True},
    "phi4":{"url":"https://openrouter.ai/api/v1/chat/completions","key":os.environ.get("OPENROUTER_API_KEY",""),"model":"microsoft/phi-4","json":True,"pri":4,"free":True},
    "openrouter_free":{"url":"https://openrouter.ai/api/v1/chat/completions","key":os.environ.get("OPENROUTER_API_KEY",""),"model":"openrouter/free","json":True,"pri":5,"free":True},
    "openrouter":{"url":"https://openrouter.ai/api/v1/chat/completions","key":os.environ.get("OPENROUTER_API_KEY",""),"model":"google/gemma-4-26b-a4b-it:free","json":True,"pri":6,"free":True},

    "together":{"url":"https://api.together.xyz/v1/chat/completions","key":os.environ.get("TOGETHER_API_KEY",""),"model":"meta-llama/Llama-3.3-70B-Instruct-Turbo","json":True,"pri":3,"free":True,"max_tokens":4096},
        "nvidia":{"url":"https://integrate.api.nvidia.com/v1/chat/completions","key":os.environ.get("NVIDIA_API_KEY",""),"model":"deepseek-ai/deepseek-v4-flash","json":True,"pri":7,"free":True},
    "ollama_local":{"url":"http://localhost:11434/api/generate","key":"","model":"gemma3:1b","json":False,"pri":2,"free":True,"stream":True},
    "ollama_free":{"url":"https://ollama-free-api.vercel.app/v1/chat/completions","key":"","model":"qwen2.5:7b","json":True,"pri":8,"free":True},
    "gpt4free":{"url":"https://api.g4f.icu/v1/chat/completions","key":"","model":"gpt-4o-mini","json":True,"pri":9,"free":True},
}

router_hits=0; router_misses=0
cache = OrderedDict()
cache_max = 100
cache_ttl = 1800
cache_hits = 0
cache_misses = 0
cache_lock = threading.Lock()

def router_route(q):
    global router_hits, router_misses
    ql=q.lower().strip()
    rules=[(r"\b(che ore sono|che ora è)\b",lambda:{"text":f"Sono le {datetime.now().strftime('%H:%M:%S')}","routed":True,"provider":"local-router"}),(r"\b(quanta ram|memoria libera)\b",lambda:{"text":"RAM: "+_ram_text(),"routed":True,"provider":"local-router"}),(r"\b(stato rete|internet)\b",lambda:{"text":"Rete: "+("ONLINE" if is_online() else "OFFLINE"),"routed":True,"provider":"local-router"}),(r"\b(chi sei|come ti chiami)\b",lambda:{"text":"FangBridge v4.9 | Gateway v10 Streaming | 9 LLM | 26 rules","routed":True,"provider":"local-router"})]
    for pat,fn in rules:
        if _re().search(pat,ql): router_hits+=1; return fn()
    router_misses+=1; return None

def cache_get(p):
    global cache_hits,cache_misses
    k=_hashlib().sha256(p.encode()).hexdigest()[:12]
    with cache_lock:
        if k in cache and time.time()-cache[k]['ts']<cache_ttl:
            cache.move_to_end(k); cache_hits+=1; return cache[k]['data']
        cache_misses+=1; return None

def cache_set(p,v):
    k=_hashlib().sha256(p.encode()).hexdigest()[:12]
    with cache_lock:
        if k in cache: cache.move_to_end(k)
        else:
            if len(cache)>=cache_max: cache.popitem(last=False)
            cache[k]={'data':v,'ts':time.time()}

def parse(body,prov):
    try: data=json.loads(body)
    except (json.JSONDecodeError, TypeError): return None
    if "error" in data: return None
    text=None
    try:
        if "candidates" in data:
            parts = data["candidates"][0].get("content",{}).get("parts",[])
            if isinstance(parts, list):
                text = "".join(p.get("text","") for p in parts if isinstance(p, dict))
        elif "choices" in data:
            msg = data.get("choices",[{}])[0].get("message",{})
            text = msg.get("content") or msg.get("reasoning","")
    except (AttributeError, IndexError, KeyError, TypeError):
        return None
    if not text or not text.strip(): return None
    return {"text":text.strip(),"model":data.get("model",prov),"streaming":False}

def call_cloud(name,prompt):
    cfg=PROVIDERS.get(name)
    if not cfg: return None
    if cfg["key"]=="" and name not in ["ollama_free","gpt4free"]:pass
    elif not cfg["key"] and name not in ["ollama_free","gpt4free"]:return None
    full=prompt+('\nJSON: {"answer":"..."}' if cfg["json"] else "")
    if name=="gemini":
        body={"contents":[{"parts":[{"text":full}]}]}; url=f"{cfg['url']}?key={cfg['key']}"; hdrs={"Content-Type":"application/json"}
    else:
        body={"model":cfg["model"],"messages":[{"role":"user","content":full}]}
        if cfg["json"]:body["response_format"]={"type":"json_object"}
        url=cfg["url"]; hdrs={"Content-Type":"application/json"}
        if cfg["key"] and name not in ["ollama_free","gpt4free"]:hdrs["Authorization"]=f"Bearer {cfg['key']}"
    try:
        req=_urllib()[0].Request(url,data=json.dumps(body).encode(),headers=hdrs,method="POST")
        with _urllib()[0].urlopen(req,timeout=30) as r: return parse(r.read().decode(),name)
    except (_urllib()[1].URLError, OSError, ValueError): return None

def call_cloud_stream(name,prompt):
    """Streaming: yields SSE chunks token by token."""
    cfg=PROVIDERS.get(name)
    if not cfg or not cfg["key"]:
        if name not in ["ollama_free","gpt4free"]: yield json.dumps({"error":f"{name} not configured"}); return
    full=prompt+('\nJSON: {"answer":"..."}' if cfg["json"] else "")
    body={"model":cfg["model"],"messages":[{"role":"user","content":full}],"stream":True}
    if cfg["json"]:body["response_format"]={"type":"json_object"}
    url=cfg["url"]; hdrs={"Content-Type":"application/json"}
    if cfg["key"] and name not in ["ollama_free","gpt4free"]:hdrs["Authorization"]=f"Bearer {cfg['key']}"
    try:
        req=_urllib()[0].Request(url,data=json.dumps(body).encode(),headers=hdrs,method="POST")
        with _urllib()[0].urlopen(req,timeout=60) as r:
            buffer=""
            for chunk in iter(lambda:r.read(1),b''):
                if not chunk:break
                text=chunk.decode(); buffer+=text
                while "\n" in buffer:
                    line,buffer=buffer.split("\n",1); line=line.strip()
                    if not line:continue
                    if line.startswith("data: "):
                        data=line[6:]
                        if data=="[DONE]": yield json.dumps({"done":True,"provider":name,"streaming":True}); return
                        try:
                            obj=json.loads(data)
                            if "choices" in obj:
                                delta=obj["choices"][0].get("delta",{}); content=delta.get("content","")
                                if content: yield json.dumps({"token":content,"provider":name,"streaming":True})
                        except (json.JSONDecodeError, AttributeError, TypeError): pass
        yield json.dumps({"done":True,"provider":name,"streaming":True})
    except Exception as e: yield json.dumps({"error":str(e),"provider":name})

SPECIALIZATIONS={"code":["phi4","deepseek"],"reasoning":["gemini","phi4"],"factual":["gemini"],"creative":["gpt4free"],"fast":["ollama_free"],"general":["openrouter_free"]}
COMPLEX_KW=["spiega","analizza","debug","ottimizza","refactor","architettura","security","test","confronta","perché"]
ENSEMBLE_SIZE=3

def classify_domain(p):
    p=p.lower()
    if any(w in p for w in ["codice","code","funzione","bug","python","rust"]): return "code"
    if any(w in p for w in ["perché","analizza","pensi","valuta"]): return "reasoning"
    if any(w in p for w in ["fatto","dato","quando","dove"]): return "factual"
    if any(w in p for w in ["scrivi","poesia","storia","crea"]): return "creative"
    return "general"

def is_complex(p):
    p=p.lower()
    if len(p)>200: return True
    return any(kw in p for kw in COMPLEX_KW)

def _check_ram():
    """Guard: don't launch ensemble if RAM < 300MB."""
    free_mb = _meminfo().get('MemAvailable', 0) // 1024
    if 0 < free_mb < 300:
        print(f"[gateway] LOW RAM ({free_mb}MB) — skipping ensemble, using single provider", file=sys.stderr)
        return False
    return True




# ═══ FREE-FIRST ROUTING (added 2026-05-22) ═══
PRIORITY_ORDER = [
    ("gemini", "gemini", 500, "daily"),        # 500 req/day free
    ("groq", "groq", 30000, "monthly"),        # ~30K tokens/min free
    ("nvidia", "nvidia", 5000, "total"),
    ("together", "together", 99999, "total"),  # $5 free credit       # 5000 credits free
    ("phi4", "phi4", 99999, "daily"),          # OpenRouter free
    ("openrouter_free", "openrouter_free", 99999, "daily"),  # 25 models free
    ("ollama_free", "ollama_free", 99999, "daily"),  # Local, unlimited
    ("gpt4free", "gpt4free", 99999, "daily"),  # Free tier
    ("deepseek", "deepseek", 0, "paid"),       # PAID — last resort
]

# Usage counters (reset on restart — persistent in SQLite planned)
_usage: dict = {}
_reset_day = time.strftime("%Y-%m-%d")

def _track_usage(provider):
    """Track provider usage. Returns True if quota remaining."""
    global _reset_day
    today = time.strftime("%Y-%m-%d")
    if today != _reset_day:
        _usage.clear()
        _reset_day = today
    _usage[provider] = _usage.get(provider, 0) + 1
    # Check quota
    for name, key, quota, period in PRIORITY_ORDER:
        if key == provider:
            if quota == 0:  # paid — always allow
                return True
            if period == "daily" and _usage[provider] > quota:
                return False
            if period in ("monthly", "total") and _usage[provider] > quota:
                return False
            return True
    return True

def free_provider_remaining():
    """Return dict of remaining quotas."""
    return {name: {"used": _usage.get(key, 0), "quota": quota, "period": period}
            for name, key, quota, period in PRIORITY_ORDER}


def ensemble_ask(prompt,providers=None):
    """Ensemble with asyncio parallel execution (v11)."""
    if providers is None: providers=["gemini","phi4","openrouter_free"]

    if not _check_ram():
        # Fall back to single provider if RAM is low
        return call_cloud(providers[0], prompt)

    async def _call_async(name):
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, call_cloud, name, prompt)

    async def _run_ensemble():
        tasks = [_call_async(p) for p in providers[:ENSEMBLE_SIZE]]
        return await asyncio.gather(*tasks)

    try:
        responses = asyncio.run(_run_ensemble())
    except RuntimeError:
        # Already in event loop, use ThreadPool fallback
        responses=[]
        with _concurrent().ThreadPoolExecutor(max_workers=ENSEMBLE_SIZE) as ex:
            futures={ex.submit(call_cloud,p,prompt):p for p in providers[:ENSEMBLE_SIZE]}
            for f in _concurrent().as_completed(futures):
                r=f.result()
                if r: r["ensembler"]=futures[f]; responses.append(r)

    responses = [r for r in responses if r is not None]
    if len(responses)==1: responses[0]["ensemble"]="single";return responses[0]
    if responses:
        best=max(responses,key=lambda r:len(r.get("text",""))); best["ensemble"]=True; best["voters"]=len(responses); best["streaming"]=False; best["async"]=True
        return best
    return None

def smart_route(prompt,force_provider=None,stream=False):
    if force_provider and force_provider in PROVIDERS:
        if stream: return list(call_cloud_stream(force_provider,prompt))
        return call_cloud(force_provider,prompt)
    local=router_route(prompt)
    if local: local["streaming"]=False; return local
    cached=cache_get(prompt)
    if cached: cached["cached"]=True; cached["streaming"]=False; return cached
    if not is_online(): return {"text":"OFFLINE","provider":"offline","streaming":False}

    # Streaming for simple queries (non-ensemble, non-complex)
    if stream and not is_complex(prompt):
        domain=classify_domain(prompt); providers=SPECIALIZATIONS.get(domain,["openrouter_free"])[:1]
        tokens=[]
        for token_json in call_cloud_stream(providers[0],prompt):
            tokens.append(token_json)
        # Build final text from tokens
        full_text=""
        for t_json in tokens:
            try:
                d=json.loads(t_json)
                if d.get("token"): full_text+=d["token"]
            except (json.JSONDecodeError, AttributeError, TypeError): pass
        result={"text":full_text.strip(),"provider":providers[0],"streaming":True}
        cache_set(prompt,result); return result

    # Complexity check → Ensemble (sync)
    if is_complex(prompt):
        domain=classify_domain(prompt); providers=SPECIALIZATIONS.get(domain,["gemini","phi4","openrouter_free"])[:ENSEMBLE_SIZE]
        result=ensemble_ask(prompt,providers)
        if result: cache_set(prompt,result); return result

    # Simple single provider
    domain=classify_domain(prompt); providers=SPECIALIZATIONS.get(domain,["openrouter_free"])[:1]
    return {"text":"All free providers exhausted — retry later or use force_provider","provider":"none"}


# A2A dispatch — call other MCP servers from Hands
def hand_a2a_dispatch(route_name, args=None):
    """Execute a cross-server A2A route from Hands."""
    import json
    import subprocess
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
        "params":{"name":"a2a_route","arguments":{"route":route_name}}})
    r = subprocess.run(["python3",
        os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_a2a.py")],
        input=req+"\n", capture_output=True, text=True, timeout=20)
    for line in r.stdout.strip().split("\n"):
        try:
            resp = json.loads(line)
            if "result" in resp:
                return json.loads(resp["result"]["content"][0]["text"])
        except (json.JSONDecodeError, KeyError, IndexError, TypeError): pass
    return {"error": "A2A dispatch failed"}


def hand_token_guardian():
    """Token Guardian: monitor free provider quotas, warn before exhaustion."""
    import json
    import subprocess
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_free_status","arguments":{}}})
    r = subprocess.run(["python3","/path/to/fangbridge/mcp-servers/llm_gateway.py"],input=req+"\n",capture_output=True,text=True,timeout=10)
    for line in r.stdout.strip().split("\n"):
        try:
            resp = json.loads(line)
            if "result" in resp:
                data = json.loads(resp["result"]["content"][0]["text"])
                warnings = []
                for name, info in data.items():
                    quota = info.get("quota",0)
                    used = info.get("used",0)
                    if quota > 0:
                        pct = used/max(quota,1)*100
                        if pct > 80:
                            warnings.append(f"{name}: {pct:.0f}% used ({used}/{quota})")
                if warnings:
                    return {"status":"WARNING","providers":warnings,"action":"Reduce usage or switch to paid"}
                return {"status":"OK","providers":len(data),"message":"All quotas healthy"}
        except (json.JSONDecodeError, KeyError, IndexError, TypeError, AttributeError): pass
    return {"status":"ERROR","message":"Could not check quotas"}

def handle(req: dict) -> dict:
    m=req.get("method",""); rid=req.get("id",0)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"llm_gateway_call","description":"Smart Router v10 with streaming","inputSchema":{"type":"object","properties":{"prompt":{"type":"string"},"provider":{"type":"string"},"stream":{"type":"boolean"}},"required":["prompt"]}},
            {"name":"llm_gateway_stream","description":"Stream response token-by-token via SSE","inputSchema":{"type":"object","properties":{"prompt":{"type":"string"},"provider":{"type":"string"}},"required":["prompt"]}},
            {"name":"llm_gateway_rate_stats","description":"Rate limiter stats","inputSchema":{"type":"object"}},
            {"name":"llm_gateway_free_status","description":"Free provider quotas remaining","inputSchema":{"type":"object"}},
            {"name":"llm_gateway_status","description":"Full status","inputSchema":{"type":"object"}},
        ]}}
    elif m=="tools/call":
        p=req.get("params",{}); t=p.get("name",""); a=p.get("arguments",{})
        if t=="llm_gateway_status":
            t=router_hits+router_misses; hr=f"{router_hits/t*100:.0f}%" if t else "0%"
            s={"online":is_online(),"router":{"hits":router_hits,"misses":router_misses,"rate":hr},"cache":{"hits":cache_hits,"misses":cache_misses},"providers":len(PROVIDERS),"streaming":True}
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(s,indent=2)}]}}
        elif t=="llm_gateway_call":
            prompt=a.get("prompt",""); force=a.get("provider",""); use_stream=a.get("stream",False)
            r=smart_route(prompt,force if force in PROVIDERS else None,use_stream)
            if r is None:
                return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"error":"Provider unavailable — check API key or network","text":""})}]}}
            elif isinstance(r,dict):
                return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
            elif isinstance(r,(list,tuple)):
                return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":"".join(str(x) for x in r)}]}}
            else:
                return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":str(r)}]}}
        elif t=="llm_gateway_free_status": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(free_provider_remaining())}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    free=sum(1 for c in PROVIDERS.values() if c["free"])
    log(f"Gateway v10 | Streaming reactivated | {free} free providers | Online:{is_online()}")
    for line in sys.stdin:
        if not line.strip(): continue
        try:req=json.loads(line);resp=handle(req);sys.stdout.write(json.dumps(resp)+"\n");sys.stdout.flush()
        except Exception as e:sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n");sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
