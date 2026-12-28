#!/usr/bin/env python3
"""FangBridge Self-Healing — Auto-ripara servizi. 0€, ~40 MB RAM."""
import json
import os
import subprocess
import time

# Solo servizi tenuti accesi per decisione operator (Fase 17): mai riavviare
# OpenFang/gateway/memory/bridge fermi per scelta (verificato 2026-12-22).
SERVICES = ["engram-http", "fangbridge-idle"]

def heal():
    actions = []

    for svc in SERVICES:
        r = subprocess.run(f"systemctl --user is-active {svc}.service 2>/dev/null",
                          shell=True, capture_output=True, text=True, timeout=5)
        if r.returncode != 0 and r.stdout.strip() != "active":
            subprocess.run(f"systemctl --user restart {svc}.service 2>/dev/null", shell=True, timeout=10)
            actions.append(f"restarted {svc}")

    # RAM check (systemd-oomd handles this natively on Ubuntu 26.04)
    r = subprocess.run("free -m|grep Mem|awk '{print $7}'", shell=True, capture_output=True, text=True)
    try:
        ram_free = int(r.stdout.strip())
        if ram_free < 300:
            actions.append(f"RAM critical ({ram_free}MB) — systemd-oomd will handle")
    except: pass

    # Rotate large logs
    logs_dir = os.path.expanduser("~/.deepseek/logs")
    if os.path.exists(logs_dir):
        for root, dirs, files in os.walk(logs_dir):
            for fname in files:
                fpath = os.path.join(root, fname)
                try:
                    if os.path.getsize(fpath) > 50_000_000:
                        os.rename(fpath, f"{fpath}.{int(time.time())}")
                        actions.append(f"rotated {fname}")
                except: pass

    return {"healed": len(actions), "actions": actions, "ts": time.strftime("%H:%M:%S")}

def handle(req):
    meth = req.get("method", "")
    rid = req.get("id", 1)
    if meth == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "self_healing_run", "description": "Restart dead services and rotate large logs",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "self_healing_status", "description": "Check last healing result",
             "inputSchema": {"type": "object", "properties": {}}}]}}
    if meth == "tools/call":
        r = heal()
        return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(r, indent=2)}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
