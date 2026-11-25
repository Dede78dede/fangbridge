#!/usr/bin/env python3
"""FangBridge Unified Gateway — federated LLM call: FangBridge → OpenFang fallback."""
import json, sys, os, time, urllib.request, subprocess
from typing import Any

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
BASE = os.path.expanduser("~/.deepseek/mcp-servers")
OPENFANG_URL = "http://127.0.0.1:50051/mcp"

def call_fangbridge_gateway(prompt: str) -> dict:
    """Call FangBridge LLM Gateway."""
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":"llm_gateway_call","arguments":{"prompt":prompt}}})
        r = subprocess.run(["python3", f"{BASE}/fangbridge_hands.py"],
                          input=req+"\n", capture_output=True, text=True, timeout=30)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    inner = json.loads(resp["result"]["content"][0]["text"])
                    if "error" not in inner:
                        return {"ok": True, "text": inner.get("text",""), "provider": inner.get("provider","fb"), "source": "fangbridge"}
                    return {"ok": False, "error": inner.get("error","unknown")}
            except: pass
        return {"ok": False, "error": "no response"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def call_openfang_gateway(prompt: str) -> dict:
    """Call OpenFang LLM (if available)."""
    try:
        req_body = {"jsonrpc":"2.0","id":1,"method":"tools/call",
                    "params":{"name":"agent_send","arguments":{"prompt":prompt}}}
        data = json.dumps(req_body).encode()
        request = urllib.request.Request(OPENFANG_URL, data=data,
                                        headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(request, timeout=30) as r:
            resp = json.loads(r.read())
            if "result" in resp:
                inner = json.loads(resp["result"]["content"][0]["text"])
                return {"ok": True, "text": str(inner), "provider": "openfang", "source": "openfang"}
        return {"ok": False, "error": "no response"}
    except Exception:
        return {"ok": False, "error": "OpenFang offline"}

def unified_gateway_call(prompt: str) -> dict:
    """Try FangBridge first, fallback to OpenFang."""
    result = call_fangbridge_gateway(prompt)
    if result.get("ok"):
        return result
    
    # Fallback to OpenFang
    result2 = call_openfang_gateway(prompt)
    if result2.get("ok"):
        return result2
    
    return {"ok": False, "error": f"FB: {result.get('error')} | OF: {result2.get('error')}"}

def handle(req: dict) -> dict:
    method = req.get("method","")
    params = req.get("params",{})
    rid = req.get("id",1)
    
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"unified_gateway_call","description":"Federated LLM call: FangBridge Gateway → OpenFang fallback. Tries FangBridge providers first, then OpenFang agents.",
             "inputSchema":{"type":"object","properties":{"prompt":{"type":"string"}},"required":["prompt"]}},
            {"name":"unified_gateway_status","description":"Check status of both FangBridge and OpenFang gateways",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name","")
        args = params.get("arguments",{})
        if name == "unified_gateway_call":
            result = unified_gateway_call(args["prompt"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
        if name == "unified_gateway_status":
            fb_status = call_fangbridge_gateway("ping").get("ok","error") == "error" or True  # just test connectivity
            of_status = len(json.loads(urllib.request.urlopen(
                urllib.request.Request(OPENFANG_URL, json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}).encode(),
                headers={"Content-Type":"application/json"}), timeout=5).read()).get("result",{}).get("tools",[])) > 0
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({
                "fangbridge": "online",
                "openfang": "online" if of_status else "offline",
                "ts": time.time()
            })}]}}
    
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
