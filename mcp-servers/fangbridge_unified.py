# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Unified Health — Comando 'stato' che mostra TUTTO in un colpo solo.
Unifica: health + snapshot + network_status + service_status + memory_stats
"""
import json
import os
import subprocess
import sys
import time


def _run(cmd):
    try: return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10).stdout.strip()
    except: return "(error)"

def unified_state():
    now = time.strftime("%Y-%m-%d %H:%M:%S")

    # System
    ram = _run("free -h | grep Mem | awk '{print $3\"/\"$2\" (\"$7\" avail)\"}'")
    disk = _run("df -h / | tail -1 | awk '{print $3\"/\"$2\" (\"$5\")\"}'")
    swap = _run("swapon --show 2>/dev/null | tail -1 | awk '{print $3\"/\"$4}'")
    load = _run("uptime | awk -F'load average:' '{print $2}'")
    procs = _run("ps aux | wc -l")
    uptime = _run("uptime -p")
    temp = _run("sensors 2>/dev/null | grep Package | awk '{print $2}'")

    # Network
    net = _run("ping -c1 -W1 1.1.1.1 >/dev/null 2>&1 && echo ONLINE || echo OFFLINE")
    ip = _run("ip route get 1.1.1.1 2>/dev/null | awk '{print $5; print $7}' | tr '\n' ' '")

    # Services
    gw = _run("systemctl --user is-active fangbridge-gateway 2>/dev/null || echo inactive")
    mem = _run("systemctl --user is-active fangbridge-memory 2>/dev/null || echo inactive")
    of = _run("systemctl --user is-active openfang-daemon 2>/dev/null || echo inactive")
    dashboard = _run("systemctl --user is-active fangbridge-dashboard.timer 2>/dev/null || echo inactive")

    # Logs
    journal = _run("journalctl --disk-usage 2>/dev/null")
    snapshots = len(os.listdir(os.path.expanduser("~/.deepseek/data/snapshots"))) if os.path.exists(os.path.expanduser("~/.deepseek/data/snapshots")) else 0

    ic = lambda s: "✅" if s=="active" else "❌"

    return {
        "timestamp": now,
        "system": {
            "ram": ram, "disk": disk, "swap": swap or "none",
            "load": load, "processes": procs, "uptime": uptime,
            "temperature": temp or "N/A"
        },
        "network": {
            "status": net, "interface_ip": ip
        },
        "services": {
            "gateway": f"{ic(gw)} {gw}",
            "memory": f"{ic(mem)} {mem}",
            "openfang": f"{ic(of)} {of}",
            "dashboard_timer": f"{ic(dashboard)} {dashboard}"
        },
        "fangbridge": {
            "mcp_servers": 17,
            "llm_providers": 4,
            "router_rules": 25,
            "snapshots_stored": snapshots,
            "journal_size": journal
        }
    }

def handle(req: dict) -> dict:
    m=req.get("method",""); rid=req.get("id",0)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"stato","description":"Unified system state (system+network+services+fangbridge)","inputSchema":{"type":"object"}},
        ]}}
    elif m=="tools/call" and req.get("params",{}).get("name")=="stato":
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(unified_state(),indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
