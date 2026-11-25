#!/usr/bin/env python3
"""FangBridge Dynamic Model Router — selects best local model for each task."""
import json, sys, os, time, subprocess
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
BASE = os.path.expanduser("~/.deepseek/mcp-servers")

# ─── Model catalog ───
MODELS = {
    "gemma3:1b":       {"size_mb": 800,  "best_for": ["summary","classification","facts","embedding","chat_light"]},
    "qwen2.5:0.5b":    {"size_mb": 400,  "best_for": ["classification","intent","keyword","fast_reply"]},
    "tinyllama:1.1b":  {"size_mb": 700,  "best_for": ["code","completion","syntax","refactor"]},
    "phi3:3.8b-q2_K":  {"size_mb": 1500, "best_for": ["reasoning","complex_qa","debate","planning"]},
}

# ─── Task → Model mapping ───
TASK_MAP = {
    "summary":       "gemma3:1b",
    "classification":"qwen2.5:0.5b",
    "facts":         "gemma3:1b",
    "embedding":     "gemma3:1b",
    "code":          "tinyllama:1.1b",
    "completion":    "tinyllama:1.1b",
    "refactor":      "tinyllama:1.1b",
    "reasoning":     "phi3:3.8b-q2_K",
    "debate":        "phi3:3.8b-q2_K",
    "planning":      "phi3:3.8b-q2_K",
    "chat_light":    "gemma3:1b",
    "fast_reply":    "qwen2.5:0.5b",
    "intent":        "qwen2.5:0.5b",
}

OLLAMA_URL = "http://localhost:11434/api/generate"

def select_model(task_type: str) -> str:
    """Select best model for a task type."""
    return TASK_MAP.get(task_type, "gemma3:1b")  # default

def call_ollama(model: str, prompt: str, stream: bool = False) -> dict:
    """Call Ollama API."""
    try:
        import urllib.request
        data = json.dumps({"model": model, "prompt": prompt, "stream": stream}).encode()
        req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.loads(r.read())
            return {"ok": True, "text": resp.get("response",""), "model": model, "tokens": resp.get("eval_count",0)}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def list_models() -> list[str]:
    """List available Ollama models."""
    try:
        r = subprocess.run(["ollama","list"], capture_output=True, text=True, timeout=10)
        return [l.split()[0].strip() for l in r.stdout.strip().split("\n")[1:] if l.strip()]
    except:
        return []

def dynamic_call(task_type: str, prompt: str) -> dict:
    """Route to best model and call it."""
    model = select_model(task_type)
    # Verify model is available, fallback to first available
    available = list_models()
    if available and model not in available:
        model = available[0]
    
    result = call_ollama(model, prompt)
    result["task_type"] = task_type
    result["selected_model"] = model
    
    # Save to memory
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":"memory_store","arguments":{"content": f"[{task_type}] {prompt[:100]} → {result.get('text','')[:200]}"}}})
        subprocess.run(["python3",f"{BASE}/fangbridge_memory.py"],
                      input=req+"\n", capture_output=True, text=True, timeout=10,
                      env={**os.environ,"GEMINI_API_KEY":os.environ.get("GEMINI_API_KEY","")})
    except: pass
    
    return result

def handle(req: dict) -> dict:
    method = req.get("method","")
    params = req.get("params",{})
    rid = req.get("id",1)
    
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"dynamic_model_call","description":"Route a task to the best local Ollama model. Specify task_type (summary/classification/code/reasoning/...) and prompt.",
             "inputSchema":{"type":"object","properties":{
                 "task_type":{"type":"string","description":"summary|classification|code|reasoning|facts|chat_light|fast_reply|intent|debate"},
                 "prompt":{"type":"string"}
             },"required":["task_type","prompt"]}},
            {"name":"dynamic_model_models","description":"List all available local Ollama models and their capabilities",
             "inputSchema":{"type":"object","properties":{}}},
            {"name":"dynamic_model_select","description":"Show which model would be selected for a given task type",
             "inputSchema":{"type":"object","properties":{"task_type":{"type":"string"}},"required":["task_type"]}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name","")
        args = params.get("arguments",{})
        if name == "dynamic_model_call":
            result = dynamic_call(args["task_type"], args["prompt"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
        if name == "dynamic_model_models":
            models = {m: MODELS.get(m.split(":")[0]+":"+m.split(":")[-1] if ":" in m else m, {}) for m in list_models()}
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"available":list_models(),"catalog":MODELS})}]}}
        if name == "dynamic_model_select":
            model = select_model(args["task_type"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"task_type":args["task_type"],"model":model})}]}}
    
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
