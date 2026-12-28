# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Balance Manager — Auto-configure based on available RAM.
4 states: NORMAL→BALANCED→ECONOMY→SURVIVAL. Monitors every 5s."""
import json
import os
import subprocess
import sys
import threading
import time

LOG = os.path.expanduser("~/.deepseek/logs/balance_manager.log")
os.makedirs(os.path.dirname(LOG), exist_ok=True)

THRESHOLDS = {"NORMAL":1500,"BALANCED":800,"ECONOMY":400,"SURVIVAL":0}
STATE_CONFIG = {
    "NORMAL":{"pool_max":8,"ensemble":3,"chrome":"free"},
    "BALANCED":{"pool_max":5,"ensemble":2,"chrome":"free"},
    "ECONOMY":{"pool_max":3,"ensemble":1,"chrome":"stop"},
    "SURVIVAL":{"pool_max":1,"ensemble":0,"chrome":"kill"},
}
current_state = "NORMAL"
transitions = 0

def log(msg):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG,'a') as f: f.write(f"[{ts}] [{current_state}] {msg}\n")

def free_ram():
    try:
        r = subprocess.run("free -m|grep Mem|awk '{print $7}'",shell=True,capture_output=True,text=True,timeout=3)
        return int(r.stdout.strip())
    except: return 99999

def determine(ram):
    for s in ["NORMAL","BALANCED","ECONOMY"]:
        if ram > THRESHOLDS[s]: return s
    return "SURVIVAL"

def apply(new_state):
    global current_state, transitions
    cfg = STATE_CONFIG[new_state]
    os.environ["FB_POOL_MAX"] = str(cfg["pool_max"])
    os.environ["FB_ENSEMBLE_SIZE"] = str(cfg["ensemble"])
    if cfg["chrome"] == "stop": subprocess.run("pkill -STOP chrome 2>/dev/null",shell=True)
    elif cfg["chrome"] == "kill": subprocess.run("pkill chrome 2>/dev/null",shell=True)
    elif cfg["chrome"] == "free" and current_state in ("SURVIVAL","ECONOMY"): subprocess.run("pkill -CONT chrome 2>/dev/null",shell=True)
    transitions += 1
    current_state = new_state
    log(f"→ {new_state} pool={cfg['pool_max']} ens={cfg['ensemble']} chrome={cfg['chrome']}")
    return {"state":new_state,"ram_mb":free_ram(),"config":cfg}

def monitor():
    last = current_state
    while True:
        ram = free_ram(); desired = determine(ram)
        if desired != last: apply(desired); last = desired
        time.sleep(5)

threading.Thread(target=monitor, daemon=True).start()

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"balance_status","description":"Current balance state","inputSchema":{"type":"object"}},
            {"name":"balance_force","description":"Force a state","inputSchema":{"type":"object","properties":{"state":{"type":"string"}},"required":["state"]}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name",""); a = p.get("arguments",{})
        if t == "balance_status": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"state":current_state,"ram_mb":free_ram(),"config":STATE_CONFIG[current_state],"transitions":transitions})}]}}
        elif t == "balance_force": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(apply(a["state"]))}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    log(f"Started at {current_state} ({free_ram()}MB)")
    for l in sys.stdin:
        if not l.strip(): continue
        try: req=json.loads(l); sys.stdout.write(json.dumps(handle(req))+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
