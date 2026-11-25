#!/usr/bin/env python3
"""FangBridge Hands Ensemble — pipeline locale: classify → summarize → generate (0 token)."""
import json, sys, os, time, urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"
BASE = os.path.expanduser("~/.deepseek/mcp-servers")

def call_ollama(model: str, prompt: str, timeout: int = 90) -> str:
    """Call Ollama and return text."""
    data = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
    req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read()).get("response", "")

def ensemble_pipeline(query: str) -> dict:
    """Run classify → summarize → generate pipeline on 3 local models."""
    start = time.time()
    steps = {}
    
    # Step 1: Classify intent (qwen2.5:0.5b, 400MB, fastest)
    try:
        intent = call_ollama("qwen2.5:0.5b", f"Classify this in 1-3 words: {query}", 60)
        steps["classify"] = {"model": "qwen2.5:0.5b", "result": intent.strip(), "ok": True}
    except Exception as e:
        steps["classify"] = {"error": str(e), "ok": False}
    
    # Step 2: Summarize if long (gemma3:1b, 815MB)
    if len(query) > 50:
        try:
            summary = call_ollama("gemma3:1b", f"Summarize in 1 sentence: {query}", 90)
            steps["summarize"] = {"model": "gemma3:1b", "result": summary.strip(), "ok": True}
        except Exception as e:
            steps["summarize"] = {"error": str(e), "ok": False}
    
    # Step 3: Generate response (gemma3:1b)
    try:
        context = f"Intent: {steps.get('classify',{}).get('result','general')}. "
        if "summarize" in steps:
            context += f"Summary: {steps['summarize']['result']}. "
        response = call_ollama("gemma3:1b", f"{context}\nRespond to: {query}", 90)
        steps["generate"] = {"model": "gemma3:1b", "result": response.strip(), "ok": True}
    except Exception as e:
        steps["generate"] = {"error": str(e), "ok": False}
    
    # Save to memory
    try:
        import subprocess
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":"memory_store","arguments":{"content": f"[ensemble] {query[:100]} → {steps.get('generate',{}).get('result','')[:200]}"}}})
        subprocess.run(["python3", f"{BASE}/fangbridge_memory.py"],
                      input=req+"\n", capture_output=True, text=True, timeout=10,
                      env={**os.environ, "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY","")})
    except: pass
    
    return {
        "query": query,
        "pipeline": ["classify", "summarize", "generate"][:len(steps)],
        "steps": steps,
        "final_response": steps.get("generate", {}).get("result", ""),
        "elapsed_s": round(time.time() - start, 1),
        "token_cost": 0,
    }

def handle(req: dict) -> dict:
    method = req.get("method","")
    params = req.get("params",{})
    rid = req.get("id",1)
    
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"hands_ensemble","description":"Run local ensemble pipeline: classify(qwen0.5b) → summarize(gemma1b) → generate(gemma1b). 0 token, all local.",
             "inputSchema":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}},
        ]}}
    
    if method == "tools/call":
        if params.get("name") == "hands_ensemble":
            result = ensemble_pipeline(params["arguments"]["query"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
    
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
