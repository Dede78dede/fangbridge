# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Cross-Integration — Memory↔LLM↔OpenFang↔Systemd↔Router↔Automations."""
import json
import os
import subprocess
import sys
import time

LOGS = os.path.expanduser("~/.deepseek/logs"); os.makedirs(LOGS, exist_ok=True)

def _mcp_call(server_cmd, tool_name, args=None):
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":tool_name,"arguments":args or {}}})
    try:
        env = {}
        r = subprocess.run(server_cmd, input=req+"\n", capture_output=True, text=True, timeout=30, env={**os.environ,**env})
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp: return json.loads(resp["result"]["content"][0]["text"])
            except: pass
    except: pass
    return None

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
GATEWAY_CMD = ["python3", f"{BASE}/llm_gateway.py"]
MEMORY_CMD = ["python3", f"{BASE}/fangbridge_memory.py"]
AUDIT_CMD = ["python3", f"{BASE}/fangbridge_audit.py"]

def inject_memory_context(prompt):
    """1. Memory → LLM: inject semantic context before call."""
    memories = _mcp_call(MEMORY_CMD, "memory_search", {"query": prompt, "top_k": 5})
    if not memories: return prompt
    parts = [f"[{m.get('collection','?')}] {m['content']}" for m in memories[:3] if m.get("score",0) > 0.3]
    return (("CONTEXT (memoria):\n"+"\n".join(parts)+"\n\nQUERY: "+prompt) if parts else prompt)

def auto_save_insight(prompt, response, provider="unknown"):
    """2. LLM → Memory: save response as memory with collection tagging."""
    coll = "observation"
    if any(w in prompt.lower() for w in ["fatto","fact","dato","data"]): coll = "world"
    elif any(w in prompt.lower() for w in ["credo","opinion","penso"]): coll = "opinion"
    elif any(w in prompt.lower() for w in ["successo","evento","experience"]): coll = "experience"
    _mcp_call(MEMORY_CMD, "memory_store", {"content":f"Q:{prompt[:150]}\nA:{response[:400]}","collection":coll,"tags":["auto-saved",provider]})
    _mcp_call(AUDIT_CMD, "audit_record", {"agent":"cross","tool":"auto_save","params":{"coll":coll,"len":len(response)}})
    return {"saved": True, "collection": coll}

def systemd_health_loop():
    """3. Systemd → Router: check services, auto-restart if down, notify."""
    results = {}
    for svc in ["fangbridge-gateway","fangbridge-memory"]:
        s = subprocess.run(f"systemctl --user is-active {svc}",shell=True,capture_output=True,text=True).stdout.strip()
        if s != "active":
            subprocess.run(f"systemctl --user restart {svc}",shell=True,timeout=10)
            time.sleep(2)
            ns = subprocess.run(f"systemctl --user is-active {svc}",shell=True,capture_output=True,text=True).stdout.strip()
            results[svc] = {"was":s,"action":"restart","now":ns}
            subprocess.run(["notify-send","-i","dialog-warning","FangBridge",f"{svc}: {s} → {ns}"],env={**os.environ,"DISPLAY":":0","DBUS_SESSION_BUS_ADDRESS":"unix:path=/run/user/1000/bus"},timeout=5)
            _mcp_call(AUDIT_CMD,"audit_record",{"agent":"cross","tool":"auto-remediate","params":{"svc":svc,"was":s,"now":ns}})
        else: results[svc] = {"status":"active"}
    return results

def of_memory_bridge(agent, action, content=""):
    """4. OpenFang → Memory: bridge agent actions to semantic memory."""
    if action == "pre":
        mems = _mcp_call(MEMORY_CMD,"memory_search",{"query":content or agent,"top_k":3})
        return {"loaded":len(mems) if mems else 0}
    elif action == "post":
        _mcp_call(MEMORY_CMD,"memory_store",{"content":f"[{agent}] {content}","collection":"experience","tags":["openfang",agent]})
        return {"saved":True}
    return {"error":"unknown action"}

def handle(req: dict) -> dict:
    m=req.get("method",""); rid=req.get("id",0)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"cross_inject","description":"Inject memory context into prompt","inputSchema":{"type":"object","properties":{"prompt":{"type":"string"}},"required":["prompt"]}},
            {"name":"cross_save","description":"Auto-save LLM response to memory","inputSchema":{"type":"object","properties":{"prompt":{"type":"string"},"response":{"type":"string"},"provider":{"type":"string"}},"required":["prompt","response"]}},
            {"name":"cross_health","description":"Systemd service health + auto-remediation","inputSchema":{"type":"object"}},
            {"name":"cross_of_bridge","description":"OpenFang↔Memory bridge","inputSchema":{"type":"object","properties":{"agent":{"type":"string"},"action":{"type":"string","enum":["pre","post"]},"content":{"type":"string"}},"required":["agent","action"]}},
            {"name":"cross_pipeline","description":"Full pipeline: inject → health → audit","inputSchema":{"type":"object","properties":{"prompt":{"type":"string"}},"required":["prompt"]}},
        ]}}
    elif m=="tools/call":
        p=req.get("params",{}); t=p.get("name",""); a=p.get("arguments",{}); r={}
        if t in ["cross_inject","cross_pipeline"]: r["enriched"] = inject_memory_context(a.get("prompt",""))
        if t in ["cross_health","cross_pipeline"]: r["health"] = systemd_health_loop()
        if t == "cross_save": r["saved"] = auto_save_insight(a["prompt"],a["response"],a.get("provider","unknown"))
        if t == "cross_of_bridge": r["bridge"] = of_memory_bridge(a["agent"],a["action"],a.get("content",""))
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
