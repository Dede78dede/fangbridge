#!/usr/bin/env python3
"""FangBridge Zero-Cost Mode — Tutto a 0€ via free providers + Ollama."""
import json, sys, os, time

ZERO_FILE = os.path.expanduser("~/.deepseek/data/zero_cost_mode.json")

def is_zero() -> bool:
    try:
        with open(ZERO_FILE) as f: return json.load(f).get("enabled", False)
    except: return False

def toggle(enable=None) -> dict:
    new = not is_zero() if enable is None else enable
    with open(ZERO_FILE, 'w') as f:
        json.dump({"enabled": new, "ts": time.time()}, f)
    if new:
        return {"zero_cost": True, "provider": "free_gateway", "cost": "0€",
                "routing": {"SIMPLE": "Ollama(0€)", "MEDIUM": "Gateway free-first(0€)", "COMPLEX": "Ensemble 3 free(0€)"},
                "deactivate": "fang('/zero off')"}
    return {"zero_cost": False, "provider": "deepseek", "message": "Paid API restored"}

def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"zero_cost_toggle","description":"Toggle zero-cost ON/OFF. 0€ via free providers+Ollama.",
             "inputSchema":{"type":"object","properties":{"enable":{"type":"boolean"}}}},
            {"name":"zero_cost_status","description":"Check if zero-cost is active.",
             "inputSchema":{"type":"object","properties":{}}}]}}
    if m=="tools/call":
        t=p.get("name",""); a=p.get("arguments",{})
        r=toggle(a.get("enable")) if t=="zero_cost_toggle" else {"zero_cost":is_zero()}
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
