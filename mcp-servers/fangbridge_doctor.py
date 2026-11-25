# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Doctor — Comprehensive system diagnostic (Memos-style canonical surface).
Inspects: all 24 MCP servers, memory DB, systemd units, disk, RAM, network, logs.
"""
import json, sys, os
from fangbridge_rate_limiter import rate_check
import subprocess, time, sqlite3, glob

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
DB_PATH = os.path.expanduser("~/.deepseek/data/memory.db")
LOGS = os.path.expanduser("~/.deepseek/logs")
SYSTEMD_DIR = os.path.expanduser("~/.config/systemd/user")
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")
ENV = {**os.environ}

def doctor():
    report = {"ts": time.time(), "checks": {}}
    
    # 1. Memory DB probe (Memos-style health check)
    report["checks"]["db_probe"] = {"status": "running"}
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("SELECT 1")
        conn.execute("PRAGMA integrity_check")
        conn.close()
        report["checks"]["db_probe"] = {"status": "ok", "db": DB_PATH, "wal": os.path.exists(DB_PATH+"-wal")}
    except Exception as e:
        report["checks"]["db_probe"] = {"status": "fail", "error": str(e)}
    
    # 2. MCP server count (tools/list smoke test)
    mcp_ok = 0
    servers = {}
    for py_file in sorted(glob.glob(f"{BASE}/fangbridge_*.py")):
        name = os.path.basename(py_file).replace(".py", "")
        try:
            req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
            r = subprocess.run(["python3", py_file], input=req+"\n", capture_output=True, text=True, timeout=10, env=ENV)
            ok = '"result"' in r.stdout
            if ok: mcp_ok += 1
            servers[name] = {"ok": ok, "tools": r.stdout.count('"name"') if ok else 0}
        except:
            servers[name] = {"ok": False, "error": "timeout"}
    report["checks"]["mcp_servers"] = {"total": len(servers), "ok": mcp_ok, "list": servers}
    
    # 3. Systemd units
    units = {}
    for unit_file in glob.glob(f"{SYSTEMD_DIR}/fangbridge-*"):
        name = os.path.basename(unit_file)
        enabled = subprocess.run(f"systemctl --user is-enabled {name} 2>/dev/null", shell=True, capture_output=True, text=True).stdout.strip()
        active = subprocess.run(f"systemctl --user is-active {name} 2>/dev/null", shell=True, capture_output=True, text=True).stdout.strip()
        units[name] = {"enabled": enabled, "active": active}
    report["checks"]["systemd"] = {"units": len(units), "list": units}
    
    # 4. Disk space
    r = subprocess.run("df -h / | tail -1 | awk '{print $3\"/\"$2\" (\"$5\")\"}'", shell=True, capture_output=True, text=True)
    report["checks"]["disk"] = {"usage": r.stdout.strip()}
    
    # 5. RAM
    r = subprocess.run("free -h | grep Mem | awk '{print $3\"/\"$2\" (\"$7\" avail)\"}'", shell=True, capture_output=True, text=True)
    report["checks"]["ram"] = {"usage": r.stdout.strip()}
    
    # 6. Log directory size
    r = subprocess.run(f"du -sh {LOGS} 2>/dev/null", shell=True, capture_output=True, text=True)
    report["checks"]["logs"] = {"size": r.stdout.split()[0] if r.stdout else "0"}
    
    # 7. Network
    online = subprocess.run("ping -c1 -W1 1.1.1.1>/dev/null 2>&1 && echo YES || echo NO", shell=True, capture_output=True, text=True).stdout.strip()
    report["checks"]["network"] = {"online": online == "YES"}
    
    # 8. Engram availability
    engram_bin = "/home/linuxbrew/.linuxbrew/bin/engram"
    report["checks"]["engram"] = {"installed": os.path.exists(engram_bin)}
    
    # 9. OpenFang daemon
    openfang_port = subprocess.run("ss -tlnp | grep 4200 | wc -l", shell=True, capture_output=True, text=True).stdout.strip()
    report["checks"]["openfang"] = {"port_4200": int(openfang_port) > 0}
    
    # Summary
    ok_checks = sum(1 for c in report["checks"].values() if c.get("status") == "ok" or c.get("ok", False))
    total_checks = len(report["checks"])
    report["summary"] = f"{ok_checks}/{total_checks} checks OK"
    
    return report

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if not rate_check(req.get("client_ip","127.0.0.1")):
        return {"jsonrpc":"2.0","id":rid,"error":{"code":429,"message":"Too Many Requests"}}
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"doctor","description":"Full system diagnostic (canonical surface)","inputSchema":{"type":"object"}},
        ]}}
    elif m == "tools/call" and req.get("params",{}).get("name") == "doctor":
        r = doctor()
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
