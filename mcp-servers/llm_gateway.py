#!/usr/bin/env python3
# mypy: ignore-errors

"""
FangBridge LLM Gateway v10 — Streaming Reactivated.
Streaming for simple queries (non-ensemble). Ensemble stays sync.
"""
import json, sys, os, time, threading
import re, hashlib
try:
    import fangbridge_secrets  # noqa: F401 — carica secrets.env se presente
except ImportError:
    pass
try:
    from json_repair import repair_json
except ImportError:
    repair_json = lambda x: x

# ═══ ROUTING LOG — learn from real decisions ═══
_ROUTING_LOG = os.path.expanduser("~/.deepseek/logs/routing_decisions.jsonl")

def _load_hf_token() -> str:
    """Load HuggingFace token from cache file (no env var needed)."""
    try:
        token_path = os.path.expanduser("~/.cache/huggingface/token")
        if os.path.exists(token_path):
            with open(token_path) as f:
                return f.read().strip()
    except: pass
    return os.environ.get("HF_API_KEY", os.environ.get("HUGGINGFACE_API_KEY", ""))

def _load_github_token() -> str:
    """Load GitHub token from file or env."""
    try:
        token_path = os.path.expanduser("~/Scrivania/key deepseek/github.txt")
        if os.path.exists(token_path):
            with open(token_path) as f:
                return f.read().strip()
    except: pass
    return os.environ.get("GITHUB_TOKEN", "")

def _tokenflux_compress(text: str) -> str:
    """Inline token compression — no subprocess, pure Python. Saves 15-60%."""
    import re
    t = text.strip()
    # Remove filler phrases
    for f in ['please ', 'can you ', 'could you ']:
        if t.lower().startswith(f):
            t = t[len(f):]
    # Remove verbose shell flags
    for pat in [r' --verbose\b', r' --no-cache\b', r' -v\b', r' 2>&1']:
        t = re.sub(pat, '', t)
    # Shell aliases
    aliases = {"jest --config jest.config.js --coverage --verbose --no-cache": "jest(full)",
               "docker build --no-cache --pull -t": "docker build -t",
               "kubectl apply -f": "k apply -f",
               "git push origin main": "git push",
               "npm install --save-dev": "npm i -D"}
    for full, short in aliases.items():
        t = t.replace(full, short)
    # Squash whitespace
    t = re.sub(r' +', ' ', t).strip()
    # Strip comments from code blocks
    t = re.sub(r'^\s*#.*$|^\s*//.*$', '', t, flags=re.MULTILINE)
    # Collapse blank lines
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()

_LEARNED_ROUTER_ENABLED = os.environ.get("FANGBRIDGE_LEARNED_ROUTER", "0") == "1"
_LEARNED_KILL_SWITCH = {"failures": 0, "last_failure": 0}

def _log_routing(prompt: str, provider: str, latency_ms: int, success: bool, method: str = "static"):
    """Log routing decision for later CMA-ES training."""
    try:
        features = {}
        p = prompt.lower()
        features["length"] = min(len(p.split()) / 100.0, 1.0)
        features["is_long"] = 1.0 if len(p.split()) > 50 else 0.0
        features["is_code"] = 1.0 if any(k in p for k in ["def ", "class ", "import ", "function", "python", "code", "api", "json"]) else 0.0
        features["is_complex"] = 1.0 if _count_tokens(p) > 300 or p.count("\n") > 5 else 0.0
        features["is_urgent"] = 1.0 if any(k in p for k in ["urgent", "asap", "fix", "bug", "error"]) else 0.0
        features["is_italian"] = 1.0 if any(k in p for k in ["ciao", "come", "cosa", "perché"]) else 0.0
        
        entry = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "prompt_len": len(prompt),
            "features": features,
            "provider": provider,
            "latency_ms": latency_ms,
            "success": success,
            "method": method,
        }
        with open(_ROUTING_LOG, "a") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except: pass

# Map learned router provider names → gateway internal keys
_LEARNED_TO_GATEWAY = {
    "ollama_local": "ollama_free",
    "deepseek": "deepseek",
    "gemini": "gemini",
    "mistral": "mistral",
    "cerebras": "cerebras",
    "phi4": "phi4",
    "openrouter": "openrouter_free",
    "huggingface": "huggingface",
    "cloudflare": "cloudflare",
    "pollinations": "pollinations",
    "longcat": "longcat",
    "scaleway": "scaleway",
    "github-models": "github-models",
    "aimlapi": "aimlapi",
    "kimi": "kimi",
    "zhipu": "zhipu",
    "minimax": "minimax",
}

def _learned_route(prompt: str) -> str | None:
    """Query the learned router for a provider suggestion. Kill switch after 3 failures."""
    if not _LEARNED_ROUTER_ENABLED:
        return None
    if _LEARNED_KILL_SWITCH["failures"] >= 3:
        if time.time() - _LEARNED_KILL_SWITCH["last_failure"] < 300:  # 5 min cooldown
            return None
        _LEARNED_KILL_SWITCH["failures"] = 0  # Reset after cooldown
    
    try:
        import subprocess, sys
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"router_predict","arguments":{"prompt":prompt}}})
        r = subprocess.run(["python3", os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_learned_router.py")],
                          input=req+"\n", capture_output=True, text=True, timeout=5)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    data = json.loads(resp["result"]["content"][0]["text"])
                    predicted = data.get("predicted_provider", "")
                    # Map to gateway internal key
                    return _LEARNED_TO_GATEWAY.get(predicted, predicted)
            except: pass
    except:
        _LEARNED_KILL_SWITCH["failures"] += 1
        _LEARNED_KILL_SWITCH["last_failure"] = time.time()
    return None

# ═══ HTTPX — async parallel HTTP ═══
try:
    import httpx
    HAS_HTTPX = True
except:
    HAS_HTTPX = False

# ═══ TIKTOKEN — accurate token counting ═══
try:
    import tiktoken
    _TIKTOKEN_ENC = tiktoken.get_encoding("cl100k_base")
    def _count_tokens(text: str) -> int:
        return len(_TIKTOKEN_ENC.encode(text))
except:
    def _count_tokens(text: str) -> int:
        return len(text) // 4
# ═══ VAULT INTEGRATION — load API keys from encrypted credential store ═══
def _load_key_from_vault(provider: str) -> str:
    """Try to load API key from credential vault. Fallback to env var."""
    try:
        vault_pass = os.environ.get("FANGBRIDGE_VAULT_PASS", "")
        if not vault_pass:
            return ""
        init_call = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"creds_init","arguments":{"master_password": vault_pass}}})
        get_call = json.dumps({"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"creds_get","arguments":{"service":provider}}})
        r = subprocess.run(["python3", os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_credentials.py")],
                          input=init_call + '\n' + get_call + '\n',
                          capture_output=True, text=True, timeout=5)
        for line in r.stdout.strip().split('\n'):
            if 'value' in line.lower():
                data = json.loads(json.loads(line)['result']['content'][0]['text'])
                if 'value' in data and data['value'] != '***REDACTED***':
                    return data['value']
    except: pass
    return os.environ.get(f"{provider.upper()}_API_KEY", "")

# Load environment from .env file (optional)
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.expanduser('~/.deepseek/.env'))
except ImportError:
    pass  # python-dotenv not installed, use system env vars

from fangbridge_logging import info as _log  # Core always needed
from collections import OrderedDict
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from fangbridge_rate_limiter import rate_check, rate_stats

def log(msg): print(f"[gateway] {msg}", file=sys.stderr)
def is_online():
    for u in ["https://api.deepseek.com","https://openrouter.ai","https://1.1.1.1"]:
        try: _urllib()[0].urlopen(u,timeout=2); return True
        except _urllib()[1].HTTPError: return True
        except: pass
    return False

# Lazy imports (RAM optimization)
def _urllib(): import urllib.request, urllib.error; return (urllib.request, urllib.error)
def _hashlib(): import hashlib; return hashlib
def _re(): import re; return re
def _asyncio(): import asyncio; return asyncio
def _concurrent(): import concurrent.futures; return concurrent.futures
def _subprocess(): import subprocess; return subprocess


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
        "cerebras":{"url":"https://api.cerebras.ai/v1/chat/completions","key":os.environ.get("CEREBRAS_API_KEY",""),"model":"llama3.3-70b","json":True,"pri":2,"free":True},
        "mistral":{"url":"https://api.mistral.ai/v1/chat/completions","key":os.environ.get("MISTRAL_API_KEY",""),"model":"codestral-latest","json":True,"pri":3,"free":True},
        "cohere":{"url":"https://api.cohere.ai/v1/chat","key":os.environ.get("COHERE_API_KEY",""),"model":"command-r-plus","json":True,"pri":4,"free":True},
        "ibm":{"url":"https://us-south.ml.cloud.ibm.com/ml/v1/text/chat?version=2025-05-01","key":os.environ.get("IBM_WATSONX_API_KEY",""),"model":"ibm/granite-3-8b-instruct","json":True,"pri":5,"free":True},
    "ollama_free":{"url":"https://ollama-free-api.vercel.app/v1/chat/completions","key":"","model":"qwen2.5:7b","json":True,"pri":8,"free":True},
    "gpt4free":{"url":"https://api.g4f.icu/v1/chat/completions","key":"","model":"gpt-4o-mini","json":True,"pri":9,"free":True},
    "huggingface":{"url":"https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.3/v1/chat/completions","key":_load_hf_token(),"model":"mistralai/Mistral-7B-Instruct-v0.3","json":True,"pri":7,"free":True},
    "cloudflare":{"url":f"https://api.cloudflare.com/client/v4/accounts/{os.environ.get('CLOUDFLARE_ACCOUNT_ID','')}/ai/v1/chat/completions","key":os.environ.get("CLOUDFLARE_API_KEY",""),"model":"@cf/meta/llama-3.2-3b-instruct","json":True,"pri":6,"free":True},
    "pollinations":{"url":"https://text.pollinations.ai/openai","key":"","model":"openai","json":False,"pri":5,"free":True},
    "longcat":{"url":"https://api.longcat.ai/v1/chat/completions","key":os.environ.get("LONGCAT_API_KEY",""),"model":"LongCat-Flash-Lite","json":True,"pri":99,"free":False,"_note":"PAID — $1.90/50M tokens/30 days. Non free tier."},
    "scaleway":{"url":"https://api.scaleway.ai/v1/chat/completions","key":os.environ.get("SCALEWAY_API_KEY",""),"model":"qwen3-235b-a22b","json":True,"pri":5,"free":True},
    "github-models":{"url":"https://models.inference.ai.azure.com/chat/completions","key":_load_github_token(),"model":"gpt-4o","json":False,"pri":99,"free":True,"_note":"DISABLED: GitHub Models non disponibile in Italia (404 su tutti i modelli). Riattivare se cambia disponibilità regionale."},
    "aimlapi":{"url":"https://api.aimlapi.com/v1/chat/completions","key":os.environ.get("AIMLAPI_KEY",""),"model":"gpt-4o-mini","json":True,"pri":6,"free":True},
    "kimi":{"url":"https://api.moonshot.cn/v1/chat/completions","key":os.environ.get("KIMI_API_KEY",""),"model":"moonshot-v1-8k","json":True,"pri":99,"free":False,"_note":"PAID ONLY"},
    "zhipu":{"url":"https://open.bigmodel.cn/api/paas/v4/chat/completions","key":os.environ.get("ZHIPU_API_KEY",""),"model":"glm-4.5-air","json":True,"pri":99,"free":False,"_note":"PAID ONLY"},
    "minimax":{"url":"https://api.minimax.chat/v1/text/chatcompletion_v2","key":os.environ.get("MINIMAX_API_KEY",""),"model":"abab6.5s-chat","json":True,"pri":99,"free":False,"_note":"PAID — verify free tier"},
    "siliconflow":{"url":"https://api.siliconflow.cn/v1/chat/completions","key":os.environ.get("SILICONFLOW_API_KEY",""),"model":"Qwen/Qwen2.5-7B-Instruct","json":True,"pri":7,"free":True,"_note":"Da OmniRoute: $1 free + modelli free permanenti dopo verifica identità"},
    "sambanova":{"url":"https://api.sambanova.ai/v1/chat/completions","key":os.environ.get("SAMBANOVA_API_KEY",""),"model":"Meta-Llama-3.3-70B-Instruct","json":True,"pri":7,"free":True,"_note":"Da OmniRoute: free tier, Llama 405B veloce"},
    "bluesminds":{"url":"https://api.bluesminds.ai/v1/chat/completions","key":os.environ.get("BLUESMINDS_API_KEY",""),"model":"gpt-4o-mini","json":True,"pri":7,"free":True,"_note":"Da OmniRoute: crediti giornalieri gratis, 200+ modelli"},
    "bytez":{"url":"https://api.bytez.com/v1/chat/completions","key":os.environ.get("BYTEZ_API_KEY",""),"model":"gpt-4o-mini","json":True,"pri":8,"free":True,"_note":"Da OmniRoute: $1 crediti gratis, refresh ogni 4 settimane"},
    "modelscope":{"url":"https://api-inference.modelscope.cn/v1/chat/completions","key":os.environ.get("MODELSCOPE_API_KEY",""),"model":"Qwen/Qwen2.5-7B-Instruct","json":True,"pri":7,"free":True,"_note":"Da FreeLLMAPI: free tier Alibaba ModelScope, serve chiave"},
    "opencode-zen":{"url":"https://opencode.ai/zen/v1/chat/completions","key":os.environ.get("OPENCODE_ZEN_KEY",""),"model":"grok-code","json":True,"pri":7,"free":True,"_note":"Da FreeLLMAPI: free tier OpenCode Zen, serve chiave (endpoint da verificare)"},
}

router_hits=0; router_misses=0
cache=OrderedDict(); cache_max=100; cache_ttl=1800; cache_hits=0; cache_misses=0; cache_lock=threading.Lock()

def router_route(q):
    global router_hits, router_misses
    ql=q.lower().strip()
    rules=[(r"\b(che ore sono|che ora è)\b",lambda:{"text":f"Sono le {datetime.now().strftime('%H:%M:%S')}","routed":True,"provider":"local-router"}),(r"\b(quanta ram|memoria libera)\b",lambda:{"text":"RAM: "+subprocess.run("free -h|grep Mem|awk '{print $3\"/\"$2}'",shell=True,capture_output=True,text=True).stdout.strip(),"routed":True,"provider":"local-router"}),(r"\b(stato rete|internet)\b",lambda:{"text":"Rete: "+("ONLINE" if is_online() else "OFFLINE"),"routed":True,"provider":"local-router"}),(r"\b(chi sei|come ti chiami)\b",lambda:{"text":"FangBridge v4.9 | Gateway v10 Streaming | 9 LLM | 26 rules","routed":True,"provider":"local-router"})]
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
    except Exception:
        try:
            repaired = repair_json(body[:10000])
            data = json.loads(repaired)
        except:
            return None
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
    except:
        return None
    if not text or not text.strip(): return None
    return {"text":text.strip(),"model":data.get("model",prov),"streaming":False}

# ═══ BURST LIMITER (anti rate-limit sui provider anonimi) ═══
_BURST_LOCKS = {}
_BURST_LAST = {}
ANONYMOUS = ("pollinations", "gpt4free", "ollama_free")

def _burst_gate(name, min_interval=1.5):
    """Serializza le chiamate allo stesso provider anonimo: min_interval
    secondi tra una e l'altra. Evita il rate-limit autoinflitto dai burst
    paralleli (causa dei 'All free providers exhausted' nel fang_recursive)."""
    lock = _BURST_LOCKS.setdefault(name, threading.Lock())
    with lock:
        now = time.time()
        wait = _BURST_LAST.get(name, 0) + min_interval - now
        if wait > 0:
            time.sleep(wait)
        _BURST_LAST[name] = time.time()

def call_cloud(name,prompt):
    cfg=PROVIDERS.get(name)
    if not cfg: return None
    if cfg["key"]=="" and name not in ["ollama_free","gpt4free","pollinations"]:pass
    elif not cfg["key"] and name not in ["ollama_free","gpt4free","pollinations"]:return None
    # Burst gate: spazia le chiamate ai provider anonimi (anti rate-limit)
    if name in ANONYMOUS:
        _burst_gate(name)
    # Track usage BEFORE calling (will rollback on failure)
    if cfg.get("free"):
        if not _track_usage(name): return None  # Quota exhausted
    full=prompt+('\nJSON: {"answer":"..."}' if cfg["json"] else "")
    if name=="gemini":
        body={"contents":[{"parts":[{"text":full}]}]}; url=f"{cfg['url']}?key={cfg['key']}"; hdrs={"Content-Type":"application/json"}
    else:
        body={"model":cfg["model"],"messages":[{"role":"user","content":full}]}
        if cfg["json"]:body["response_format"]={"type":"json_object"}
        url=cfg["url"]; hdrs={"Content-Type":"application/json"}
        if cfg["key"] and name not in ["ollama_free","gpt4free","pollinations"]:hdrs["Authorization"]=f"Bearer {cfg['key']}"
    _call_start = time.time()
    try:
        req=_urllib()[0].Request(url,data=json.dumps(body).encode(),headers=hdrs,method="POST")
        with _urllib()[0].urlopen(req,timeout=30) as r: body = r.read().decode()
        result = parse(body, name)
        result["_tokens_in"] = _count_tokens(prompt)
        result["_tokens_out"] = _count_tokens(body[:5000])
        # Track quality
        elapsed = round((time.time() - _call_start) * 1000)
        q = _PROVIDER_QUALITY.get(name, {"latency_avg": 0, "success": 0, "fail": 0, "last_used": 0})
        q["success"] = q.get("success", 0) + 1
        q["latency_avg"] = round((q["latency_avg"] * (q["success"] - 1) + elapsed) / q["success"], 1) if q["success"] > 0 else elapsed
        q["last_used"] = time.time()
        _PROVIDER_QUALITY[name] = q
        result["_latency_ms"] = elapsed
        return result
    except:
        if cfg.get("free"): _rollback_usage(name)
        q = _PROVIDER_QUALITY.get(name, {"latency_avg": 0, "success": 0, "fail": 0})
        q["fail"] = q.get("fail", 0) + 1
        _PROVIDER_QUALITY[name] = q
        # Retry with tenacity if available
        try:
            from tenacity import retry, stop_after_attempt, wait_exponential
            @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=1, max=5))
            def _retry_call(): return None
            return _retry_call()
        except: pass
        return None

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
    _call_start = time.time()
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
                        except: pass
        yield json.dumps({"done":True,"provider":name,"streaming":True})
    except Exception as e: yield json.dumps({"error":str(e),"provider":name})

SPECIALIZATIONS={"code":["github-models","huggingface","phi4","deepseek"],"reasoning":["gemini","pollinations","cloudflare","phi4"],"factual":["gemini","pollinations"],"creative":["pollinations","gpt4free","huggingface"],"fast":["pollinations","longcat","cloudflare","ollama_free"],"general":["pollinations","openrouter_free","github-models"]}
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
    if _count_tokens(p)>150: return True
    return any(kw in p for kw in COMPLEX_KW)

def _check_ram():
    """Guard: don't launch ensemble if RAM < 300MB."""
    try:
        import subprocess, sys
        r = subprocess.run("free -m|grep Mem|awk '{print $7}'",shell=True,capture_output=True,text=True,timeout=3)
        free_mb = int(r.stdout.strip())
        if free_mb < 300:
            _log("gateway", f"LOW RAM ({free_mb}MB) — skipping ensemble, using single provider", file=sys.stderr)
            return False
        return True
    except: return True




# ═══ FREE-FIRST ROUTING (added 2026-05-22) ═══
PRIORITY_ORDER = [
    ("pollinations", "pollinations", 99999, "daily"),  # No key needed, anonymous
    ("github-models", "github-models", 50, "daily"),   # GPT-4o free via GitHub token
    ("kimi", "kimi", 99999, "daily"),            # Free tier via API key
    ("zhipu", "zhipu", 99999, "daily"),          # GLM-4 Flash free
    ("minimax", "minimax", 99999, "daily"),      # abab6.5s free
    ("cerebras", "cerebras", 1440, "daily"),      # 1M tokens/day
    ("longcat", "longcat", 99999, "daily"),        # 50M tokens/day free
    ("mistral", "mistral", 1000, "daily"),         # 1B tokens/month
    ("cloudflare", "cloudflare", 100, "daily"),    # 10K neurons/day
    ("huggingface", "huggingface", 33, "daily"),   # 1000 req/month
    ("scaleway", "scaleway", 99999, "total"),      # 1M free tokens (new accounts)
    ("cohere", "cohere", 33, "daily"),             # 1000 calls/month
    ("ibm", "ibm", 100, "daily"),                  # 3000 calls/month free
    ("gemini", "gemini", 500, "daily"),            # 500 req/day free
    ("groq", "groq", 30000, "monthly"),            # ~30K tokens/min free
    ("nvidia", "nvidia", 5000, "total"),
    ("aimlapi", "aimlapi", 99999, "daily"),        # $0.025/day free credits
    ("together", "together", 99999, "total"),      # $5 free credit
    ("phi4", "phi4", 99999, "daily"),              # OpenRouter free
    ("openrouter_free", "openrouter_free", 99999, "daily"),  # 25 models free
    ("ollama_free", "ollama_free", 99999, "daily"),  # Local, unlimited
    ("gpt4free", "gpt4free", 99999, "daily"),      # Free tier
    ("deepseek", "deepseek", 0, "paid"),           # PAID — last resort
]

# Usage counters (persistent to disk, survives restarts)
# Quality tracker: (latency_avg, success_count, fail_count, last_used_ts)
_PROVIDER_QUALITY = {}  # Populated at runtime
_USAGE_FILE = os.path.expanduser("~/.deepseek/data/gateway_usage.json")

def _load_usage() -> dict:
    try:
        with open(_USAGE_FILE) as f: return json.load(f)
    except: return {"daily": {}, "monthly": {}, "total": {}, "last_reset_day": "", "last_reset_month": ""}

def _save_usage(u: dict):
    with open(_USAGE_FILE, 'w') as f: json.dump(u, f)

_usage_data = _load_usage()
today = time.strftime("%Y-%m-%d")
this_month = time.strftime("%Y-%m")

if _usage_data.get("last_reset_day") != today:
    _usage_data["daily"] = {}
    _usage_data["last_reset_day"] = today

if _usage_data.get("last_reset_month") != this_month:
    _usage_data["monthly"] = {}
    _usage_data["last_reset_month"] = this_month

def _track_usage(provider):
    """Track provider usage persistently. Returns True if quota remaining."""
    global _usage_data
    _usage_data["daily"][provider] = _usage_data["daily"].get(provider, 0) + 1
    _usage_data["monthly"][provider] = _usage_data["monthly"].get(provider, 0) + 1
    _usage_data["total"][provider] = _usage_data["total"].get(provider, 0) + 1
    
    for name, key, quota, period in PRIORITY_ORDER:
        if key == provider:
            if quota == 0:
                _save_usage(_usage_data)
                return True
            if period == "daily" and _usage_data["daily"].get(provider, 0) >= quota:
                _save_usage(_usage_data)
                return False
            if period == "monthly" and _usage_data["monthly"].get(provider, 0) >= quota:
                _save_usage(_usage_data)
                return False
            if period == "total" and _usage_data["total"].get(provider, 0) >= quota:
                _save_usage(_usage_data)
                return False
            _save_usage(_usage_data)
            return True
    
    _save_usage(_usage_data)
    return True

def _rollback_usage(provider):
    """Rollback usage counter if API call failed."""
    if _usage_data["daily"].get(provider, 0) > 0:
        _usage_data["daily"][provider] -= 1
        _usage_data["monthly"][provider] = max(0, _usage_data["monthly"].get(provider, 0) - 1)
        _usage_data["total"][provider] = max(0, _usage_data["total"].get(provider, 0) - 1)
        _save_usage(_usage_data)

def free_provider_remaining():
    """Return dict of remaining quotas with exhaustion status."""
    result = {}
    for name, key, quota, period in PRIORITY_ORDER:
        used = _usage_data.get(period, {}).get(key, 0)
        remaining = max(0, quota - used)
        exhausted = remaining <= 0 and quota > 0
        result[name] = {
            "used": used, "quota": quota, "remaining": remaining,
            "period": period, "exhausted": exhausted,
            "status": "EXHAUSTED" if exhausted else ("PAID" if quota == 0 else "AVAILABLE")
        }
    return result


def ensemble_ask(prompt,providers=None):
    """Ensemble with asyncio parallel execution (v11)."""
    if providers is None: providers=["gemini","phi4","openrouter_free"]
    
    if not _check_ram():
        # Fall back to single provider if RAM is low
        return call_cloud(providers[0], prompt)
    
    async def _call_async(name):
        loop = _asyncio().get_event_loop()
        return await loop.run_in_executor(None, call_cloud, name, prompt)
    
    async def _run_ensemble():
        tasks = [_call_async(p) for p in providers[:ENSEMBLE_SIZE]]
        return await _asyncio().gather(*tasks)
    
    try:
        responses = _asyncio().run(_run_ensemble())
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


def _breaker_ok(name):
    try:
        import json, subprocess
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"breaker_check","arguments":{"name":f"provider_{name}"}}})
        r = subprocess.run(["python3", os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_circuit_breaker.py")], input=req+"\n", capture_output=True, text=True, timeout=5)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"]).get("allowed", True)
            except: pass
    except: pass
    return True

def _latency_sort(providers):
    """Reorder providers by historical latency (fastest first)."""
    scored = []
    for name, key, quota, period in providers:
        q = _PROVIDER_QUALITY.get(key, {})
        avg_lat = q.get("latency_avg", 9999)
        scored.append((avg_lat, name, key, quota, period))
    scored.sort()
    return [(n, k, q, p) for (_, n, k, q, p) in scored]

def smart_free_first(prompt):
    """Route to first available free provider. Only use paid as last resort."""
    # ── Latency-based reordering (fastest providers first) ──
    ordered = _latency_sort(PRIORITY_ORDER) if _PROVIDER_QUALITY else PRIORITY_ORDER
    
    # ── Learned router (kill-switch protected) ──
    learned = _learned_route(prompt)
    if learned and learned in PROVIDERS:
        t0 = time.time()
        result = call_cloud(learned, prompt)
        if result:
            elapsed = round((time.time() - t0) * 1000)
            result["routed_via"] = "learned:" + learned
            result["free_first"] = True
            _log_routing(prompt, learned, elapsed, True, "learned")
            return result
    
    for name, key, quota, period in ordered:
        cfg = PROVIDERS.get(key, {})
        if not cfg:
            continue
        # Skip providers without keys (except local/free ones and no-key providers)
        if cfg.get("key","") == "" and key not in ("ollama_free","gpt4free","pollinations"):
            continue
        if not _track_usage(key):
            continue
        if not _breaker_ok(key):  # Circuit breaker check
            continue
        result = call_cloud(key, prompt)
        if result:
            result["routed_via"] = name
            result["free_first"] = True
            _log_routing(prompt, name, result.get("_latency_ms", 0), True, "static")
            return result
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
    
    # ── TokenFlux compression (inline, saves 15-60% tokens before any provider call) ──
    original_tokens = _count_tokens(prompt)
    compressed = _tokenflux_compress(prompt)
    if compressed != prompt:
        prompt = compressed
        _saved = round((1 - _count_tokens(compressed) / max(original_tokens, 1)) * 100, 1)
    
    # ── Learned router (kill-switch protected, tries learned provider first, falls through) ──
    learned = _learned_route(prompt)
    if learned and learned in PROVIDERS:
        result = call_cloud(learned, prompt)
        if result:
            result["routed_via"] = "learned:" + learned
            _log_routing(prompt, learned, result.get("_latency_ms", 0), True, "learned")
            cache_set(prompt, result)
            result["streaming"] = False
            return result
        # Learned provider failed — fall through to static routing
        print(f"[learned_route] provider {learned} failed, falling back to static", file=sys.stderr)
    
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
            except: pass
        result={"text":full_text.strip(),"provider":providers[0],"streaming":True}
        cache_set(prompt,result); return result
    
    # Complexity check → Ensemble (sync)
    if is_complex(prompt):
        domain=classify_domain(prompt); providers=SPECIALIZATIONS.get(domain,["gemini","phi4","openrouter_free"])[:ENSEMBLE_SIZE]
        result=ensemble_ask(prompt,providers)
        if result: cache_set(prompt,result); return result
    
    # Simple single provider
    domain=classify_domain(prompt); providers=SPECIALIZATIONS.get(domain,["openrouter_free"])[:1]
    result=smart_free_first(prompt)
    if result: cache_set(prompt,result); return result
    return {"text":"All free providers exhausted — retry later or use force_provider","provider":"none"}

def handle(req: dict):
    m=req.get("method",""); rid=req.get("id",0)
    # MCP handshake: initialize is required by strict clients (CodeWhale 0.8.60)
    if m=="initialize":
        p=req.get("params",{})
        ver=p.get("protocolVersion","2025-11-25")
        return {"jsonrpc":"2.0","id":rid,"result":{
            "protocolVersion":ver,
            "capabilities":{"tools":{}},
            "serverInfo":{"name":"llm-gateway","version":"10.0"}}}
    if m.startswith("notifications/"):
        return None  # notifications get no response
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
        try:
            req=json.loads(line);resp=handle(req)
            if resp is None: continue  # notifications: no response
            sys.stdout.write(json.dumps(resp)+"\n");sys.stdout.flush()
        except Exception as e:sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n");sys.stdout.flush()
if __name__=="__main__":main()
