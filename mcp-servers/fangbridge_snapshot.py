# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Snapshot MCP — System state snapshots."""
import json, subprocess, time, os, sys
DIR = os.path.expanduser("~/.deepseek/data/snapshots")
os.makedirs(DIR, exist_ok=True)

def _run(cmd):
    try: return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10).stdout.strip()
    except: return "(error)"

def take():
    ts = time.strftime("%Y-%m-%dT%H:%M:%S")
    s = {"timestamp":ts,"ram":_run("free -h|grep Mem|awk '{print $3\"/\"$2}'"),"disk":_run("df -h /|tail -1|awk '{print $5}'"),"load":_run("uptime|awk -F'load average:' '{print $2}'"),"procs":_run("ps aux|wc -l"),"network":_run("ping -c1 -W1 1.1.1.1>/dev/null 2>&1 && echo ONLINE||echo OFFLINE"),"swap":_run("swapon --show 2>/dev/null|tail -1|awk '{print $3\"/\"$4}'"),"temp":_run("sensors 2>/dev/null|grep Package|head -1|awk '{print $2}'"),"services":_run("systemctl --user is-active fangbridge-gateway fangbridge-memory 2>/dev/null|tr '\n' ' '"),"journal":_run("journalctl --disk-usage 2>/dev/null"),"uptime":_run("uptime -p")}
    fn = f"{DIR}/snapshot-{ts.replace(':','-')}.json"
    with open(fn,'w') as f: json.dump(s,f)
    files = sorted(os.listdir(DIR))
    for old in files[:-168]: os.remove(f"{DIR}/{old}")
    return {"saved":ts,"file":fn,"metrics":s}

def list_snap(limit=10):
    files = sorted(os.listdir(DIR), reverse=True)[:limit]
    return [json.load(open(f"{DIR}/{f}")) for f in files if os.path.exists(f"{DIR}/{f}")]

def handle(req: dict) -> dict:
    m=req.get("method",""); rid=req.get("id",0)
    if m=="tools/list": return {"jsonrpc":"2.0","id":rid,"result":{"tools":[{"name":"snapshot_take","description":"Take system snapshot","inputSchema":{"type":"object"}},{"name":"snapshot_list","description":"List recent snapshots","inputSchema":{"type":"object"}}]}}
    elif m=="tools/call":
        p=req.get("params",{}); t=p.get("name","")
        if t=="snapshot_take": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(take(),indent=2)}]}}
        elif t=="snapshot_list": return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(list_snap(p.get("limit",10)),indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
