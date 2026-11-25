# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Policy Engine — TOML rules for agent actions."""
import json, sys, os, time
from datetime import datetime

CONFIG_PATH = os.path.expanduser("~/.deepseek/policy.toml")

def parse_toml(text):
    rules = []; cur = None
    for line in text.split("\n"):
        line = line.strip()
        if not line or line.startswith("#"): continue
        if line.startswith("[") and "rules" in line: cur = {}; rules.append(cur); continue
        if "=" in line and cur is not None:
            k,v = line.split("=",1); k=k.strip(); v=v.strip().strip('"').strip("'")
            if k=="time_window" and "," in v: v={"start":v.split(",")[0].strip(),"end":v.split(",")[1].strip()}
            cur[k]=v
    return rules

class PolicyEngine:
    def __init__(self, path=CONFIG_PATH):
        self.rules = []
        if os.path.exists(path):
            try:
                with open(path) as f: self.rules = parse_toml(f.read())
            except: pass
    def check(self, agent, tool, scope="*"):
        now = datetime.now().strftime("%H:%M")
        for r in self.rules:
            if r.get("agent","*") in ("*",agent) and r.get("tool","*") in ("*",tool) and r.get("scope","*") in ("*",scope):
                tw = r.get("time_window")
                if tw and not (tw["start"]<=now<=tw["end"]): continue
                return {"allowed":r.get("action")=="allow","reason":"rule match"}
        return {"allowed":False,"reason":"default deny"}
    def stats(self): return {"rules":len(self.rules)}

policy = PolicyEngine()

def handle(req: dict) -> dict:
    global policy
    m=req.get("method",""); rid=req.get("id",0)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"policy_check","description":"Check agent action","inputSchema":{"type":"object","properties":{"agent":{"type":"string"},"tool":{"type":"string"}},"required":["agent","tool"]}},
            {"name":"policy_reload","description":"Reload policy","inputSchema":{"type":"object"}},
        ]}}
    elif m=="tools/call":
        p=req.get("params",{}); t=p.get("name",""); a=p.get("arguments",{})
        if t=="policy_check":
            r = policy.check(a.get("agent",""), a.get("tool",""))
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t=="policy_reload":
            policy = PolicyEngine()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"reloaded":True,"rules":policy.stats()})}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
