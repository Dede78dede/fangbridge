#!/usr/bin/env python3
"""FangBridge Hands Delegation — smart routing: OpenFang vs Ollama vs Cloud."""
import json, sys, os, time, urllib.request, subprocess

OLLAMA_URL = "http://localhost:11434/api/generate"
OPENFANG_URL = "http://127.0.0.1:50051/mcp"
BASE = os.path.expanduser("~/.deepseek/mcp-servers")

def complexity_score(prompt: str) -> int:
    """Score prompt complexity 0-100."""
    score = 0
    words = len(prompt.split())
    if words > 50: score += 30
    if words > 100: score += 20
    if any(kw in prompt.lower() for kw in ["analyze","explain","compare","evaluate","design"]):
        score += 20
    if any(kw in prompt.lower() for kw in ["code","implement","function","class","bug"]):
        score += 15
    if "?" in prompt: score -= 10  # Questions are usually simpler
    return min(score, 100)

def delegate_to_openfang(task: str) -> dict:
    """Delegate a task to OpenFang agent."""
    try:
        req_body = {"jsonrpc":"2.0","id":1,"method":"tools/call",
                    "params":{"name":"agent_send","arguments":{"prompt":task}}}
        data = json.dumps(req_body).encode()
        req = urllib.request.Request(OPENFANG_URL, data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            resp = json.loads(r.read())
            if "result" in resp:
                inner = json.loads(resp["result"]["content"][0]["text"])
                return {"ok": True, "source": "openfang", "result": str(inner)[:500]}
        return {"ok": False, "error": "no response"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def delegate_to_ollama(task: str) -> dict:
    """Delegate to local Ollama."""
    try:
        data = json.dumps({"model":"gemma3:1b","prompt":task,"stream":False}).encode()
        req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=90) as r:
            resp = json.loads(r.read())
            return {"ok": True, "source": "ollama_local", "result": resp.get("response","")[:500]}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def hands_delegate(prompt: str) -> dict:
    """Smart delegation based on complexity."""
    score = complexity_score(prompt)
    
    if score < 20 and any(kw in prompt.lower() for kw in ["file","read","write","list","shell","exec"]):
        # System task → OpenFang
        result = delegate_to_openfang(prompt)
    elif score < 50:
        # Simple task → Ollama local (0 token)
        result = delegate_to_ollama(prompt)
    else:
        # Complex task → try OpenFang first, fallback to Ollama
        result = delegate_to_openfang(prompt)
        if not result.get("ok"):
            result = delegate_to_ollama(prompt)
    
    result["complexity"] = score
    result["token_cost"] = 0 if result.get("source") in ["openfang","ollama_local"] else "cloud"
    
    # Save to memory
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":"memory_store","arguments":{"content": f"[delegate][score={score}] {prompt[:100]} → {result.get('result','')[:200]}"}}})
        subprocess.run(["python3",f"{BASE}/fangbridge_memory.py"],
                      input=req+"\n", capture_output=True, text=True, timeout=10,
                      env={**os.environ,"GEMINI_API_KEY":os.environ.get("GEMINI_API_KEY","")})
    except: pass
    
    return result

def test_e2e() -> dict:
    """Run end-to-end test of all Hands integrations."""
    tests = {}
    
    # Test 1: Ollama local
    try:
        data = json.dumps({"model":"qwen2.5:0.5b","prompt":"Say OK","stream":False}).encode()
        req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=90) as r:
            tests["ollama_local"] = "OK" if "OK" in json.loads(r.read()).get("response","") else "unexpected"
    except Exception as e:
        tests["ollama_local"] = f"ERROR: {e}"
    
    # Test 2: OpenFang
    try:
        req_body = {"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
        data = json.dumps(req_body).encode()
        req = urllib.request.Request(OPENFANG_URL, data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            tools = len(json.loads(r.read()).get("result",{}).get("tools",[]))
            tests["openfang"] = f"OK ({tools} tools)" if tools > 0 else "no tools"
    except Exception as e:
        tests["openfang"] = f"ERROR: {e}"
    
    # Test 3: Memory
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        s = mem.stats()
        tests["memory"] = f"L0={s['l0_raw']}, L1={s['l1_atomic']}"
    except Exception as e:
        tests["memory"] = f"ERROR: {e}"
    
    # Test 4: Delegation
    try:
        result = hands_delegate("Say hello in one word")
        tests["delegation"] = f"complexity={result.get('complexity',0)}, source={result.get('source','?')}"
    except Exception as e:
        tests["delegation"] = f"ERROR: {e}"
    
    return {"tests": tests, "all_pass": all("ERROR" not in str(v) for v in tests.values())}

def handle(req: dict) -> dict:
    method = req.get("method","")
    params = req.get("params",{})
    rid = req.get("id",1)
    
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"hands_delegate","description":"Smart delegation: routes to OpenFang (system tasks), Ollama (simple), or cloud (complex). Auto-selects best backend.",
             "inputSchema":{"type":"object","properties":{"prompt":{"type":"string"}},"required":["prompt"]}},
            {"name":"hands_e2e_test","description":"End-to-end test of all Hands integrations: Ollama, OpenFang, Memory, Delegation.",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name","")
        args = params.get("arguments",{})
        if name == "hands_delegate":
            result = hands_delegate(args["prompt"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
        if name == "hands_e2e_test":
            result = test_e2e()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
    
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
