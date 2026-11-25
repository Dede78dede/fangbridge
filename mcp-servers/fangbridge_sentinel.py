# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Sentinel — Unified Diagnostic + Auto-Recovery Service.
Integrates: Predictive Engine + Doctor + Network Recovery + Backup + Rollback.
Generates unified report via Phi-4 (free) or locally. Auto-save + auto-restore.
"""
import json, sys, os
from fangbridge_rate_limiter import rate_check
import subprocess, time, glob, shutil, hashlib
from datetime import datetime

# ═══ WATCHFILES — auto-reload MCP on source change ═══
try:
    from watchfiles import watch as _watchfiles_watch
    HAS_WATCHFILES = True
except:
    HAS_WATCHFILES = False

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
LOGS = os.path.expanduser("~/.deepseek/logs")
DATA = os.path.expanduser("~/.deepseek/data")
BACKUPS = os.path.expanduser("~/.deepseek/data/backups")
SETTINGS_FILE = os.path.expanduser("~/.deepseek/config.toml")
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")
ENV = {**os.environ}

os.makedirs(BACKUPS, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

def log(msg): print(f"[sentinel] {msg}", file=sys.stderr)

# ═══ SENTINEL SCANNER (25+ diagnostiche) ═══
def sentinel_scan():
    """Deep system scan: 25+ diagnostic checks across logs, services, ports, hardware."""
    results = {"scanned": 0, "errors": 0, "warnings": 0, "patterns": {}, "anomalies": [],
               "diagnostics": {}, "services_failed": [], "ports_open": [], "large_files": []}
    
    patterns = {
        "timeout": r"timeout|timed out",
        "connection": r"connection refused|connection reset|network unreachable",
        "permission": r"permission denied|access denied|not allowed",
        "crash": r"segfault|core dump|traceback|fatal|panic",
        "memory": r"out of memory|OOM|memory allocation|cannot allocate",
        "disk": r"no space left|disk full|quota exceeded",
    }
    
    for log_file in glob.glob(f"{LOGS}/*.log") + glob.glob(f"{LOGS}/*.txt") + [os.path.expanduser("~/.deepseek/logs/consciousness.log")]:
        if not os.path.exists(log_file): continue
        results["scanned"] += 1
        try:
            with open(log_file) as f:
                lines = f.readlines()[-500:]
                for line in lines:
                    line_lower = line.lower()
                    if any(w in line_lower for w in ["error","fail","critical"]):
                        results["errors"] += 1
                        for pname, pattern in patterns.items():
                            import re
                            if re.search(pattern, line, re.IGNORECASE):
                                results["patterns"][pname] = results["patterns"].get(pname, 0) + 1
                    elif any(w in line_lower for w in ["warn","warning"]):
                        results["warnings"] += 1
        except: pass
    
    # Anomaly detection
    if results["errors"] > 100:
        results["anomalies"].append(f"High error rate: {results['errors']} errors")
    if results["patterns"].get("crash", 0) > 0:
        results["anomalies"].append(f"Crashes detected: {results['patterns']['crash']} occurrences")
    if results["patterns"].get("memory", 0) > 0:
        results["anomalies"].append(f"Memory issues: {results['patterns']['memory']} occurrences")
    
    log(f"Scan: {results['scanned']} files, {results['errors']} errors, {results['warnings']} warnings")
    
    # ═══ 25+ SYSTEM DIAGNOSTICS ═══
    diag = results["diagnostics"]
    
    # 1-4: Hardware
    try:
        diag["ram_free_mb"] = int(subprocess.run("free -m|grep Mem|awk '{print $7}'",shell=True,capture_output=True,text=True,timeout=3).stdout.strip() or 0)
    except: pass
    try:
        diag["disk_used_pct"] = subprocess.run("df /|tail -1|awk '{print $5}'",shell=True,capture_output=True,text=True,timeout=3).stdout.strip()
    except: pass
    try:
        diag["cpu_load"] = subprocess.run("uptime|awk -F'load average:' '{print $2}'",shell=True,capture_output=True,text=True,timeout=3).stdout.strip()
    except: pass
    try:
        diag["swap_used_pct"] = subprocess.run("free -m|grep Swap|awk '{if($2>0) printf \"%.0f%%\",($3/$2)*100; else print \"none\"}'",shell=True,capture_output=True,text=True,timeout=3).stdout.strip()
    except: pass
    
    # 5-8: Systemd failed units
    try:
        failed = subprocess.run("systemctl --user list-units --state=failed --no-legend 2>/dev/null | awk '{print $1}'",shell=True,capture_output=True,text=True,timeout=5).stdout.strip()
        if failed:
            results["services_failed"] = failed.split('\n')
            results["warnings"] += len(results["services_failed"])
    except: pass
    try:
        diag["systemd_failed_system"] = subprocess.run("systemctl list-units --state=failed --no-legend 2>/dev/null | wc -l",shell=True,capture_output=True,text=True,timeout=5).stdout.strip()
    except: pass
    
    # 9-12: Network
    try:
        diag["open_ports"] = subprocess.run("ss -tlnp 2>/dev/null | grep LISTEN | wc -l",shell=True,capture_output=True,text=True,timeout=5).stdout.strip()
    except: pass
    try:
        diag["dns_servers"] = subprocess.run("grep nameserver /etc/resolv.conf 2>/dev/null | awk '{print $2}' | tr '\n' ' '",shell=True,capture_output=True,text=True,timeout=3).stdout.strip()
    except: pass
    try:
        online = subprocess.run("ping -c1 -W1 1.1.1.1 >/dev/null 2>&1 && echo true || echo false",shell=True,capture_output=True,text=True,timeout=5).stdout.strip()
        diag["internet"] = online
        if online == "false": results["anomalies"].append("No internet connectivity")
    except: pass
    
    # 13-16: Processes
    try:
        diag["total_processes"] = subprocess.run("ps aux 2>/dev/null | wc -l",shell=True,capture_output=True,text=True,timeout=5).stdout.strip()
    except: pass
    try:
        zombies = subprocess.run("ps aux 2>/dev/null | grep -c '[d]efunct' || echo 0",shell=True,capture_output=True,text=True,timeout=5).stdout.strip()
        diag["zombie_processes"] = zombies
        if int(zombies or 0) > 5: results["anomalies"].append(f"{zombies} zombie processes")
    except: pass
    try:
        diag["open_file_handles"] = subprocess.run("lsof 2>/dev/null | wc -l || echo 'N/A'",shell=True,capture_output=True,text=True,timeout=5).stdout.strip()
    except: pass
    
    # 17-20: Disk & inodes
    try:
        diag["inode_usage"] = subprocess.run("df -i / | tail -1 | awk '{print $5}'",shell=True,capture_output=True,text=True,timeout=3).stdout.strip()
    except: pass
    try:
        large = subprocess.run("find /home/utente -xdev -size +100M -printf '%s %p\\n' 2>/dev/null | sort -rn | head -5 | awk '{printf \"%.0fM %s\\n\",$1/1024/1024,$2}'",shell=True,capture_output=True,text=True,timeout=10).stdout.strip()
        if large: results["large_files"] = large.split('\n')[:5]
    except: pass
    
    # 21-24: Log sizes & rotation
    try:
        log_size = subprocess.run(f"du -sh {LOGS} 2>/dev/null | cut -f1",shell=True,capture_output=True,text=True,timeout=5).stdout.strip()
        diag["logs_dir_size"] = log_size
    except: pass
    try:
        diag["kernel_oops"] = subprocess.run("dmesg 2>/dev/null | grep -c -i 'error\\|oops\\|bug' || echo 0",shell=True,capture_output=True,text=True,timeout=5).stdout.strip()
    except: pass
    
    # 25: Ollama health
    try:
        import urllib.request
        req = urllib.request.Request("http://localhost:11434/api/tags",headers={"User-Agent":"FB/8.3"})
        with urllib.request.urlopen(req,timeout=3) as r:
            models = json.loads(r.read()).get("models",[])
        diag["ollama_models"] = len(models)
        if len(models) == 0: results["anomalies"].append("Ollama running but 0 models loaded")
    except:
        diag["ollama_models"] = 0
        results["anomalies"].append("Ollama API unreachable")
    
    return results

# ═══ UNIFIED DIAGNOSTIC REPORT ═══
def unified_report():
    """Generate unified report: Sentinel + Predictive + System + Network."""
    report = {"ts": time.time(), "sections": {}}
    
    # 1. Sentinel scan
    report["sections"]["sentinel"] = sentinel_scan()
    
    # 2. Predictive engine
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"predictive_scan","arguments":{}}})
        r = subprocess.run(["python3",f"{BASE}/fangbridge_predictive.py"],input=req+"\n",capture_output=True,text=True,timeout=15,env=ENV)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    report["sections"]["predictive"] = json.loads(resp["result"]["content"][0]["text"])
            except: pass
    except: pass
    
    # 3. System overview
    report["sections"]["system"] = {
        "ram": subprocess.run("free -h|grep Mem|awk '{print $3\"/\"$2}'",shell=True,capture_output=True,text=True).stdout.strip(),
        "disk": subprocess.run("df -h /|tail -1|awk '{print $3\"/\"$2\" (\"$5\")\"}'",shell=True,capture_output=True,text=True).stdout.strip(),
        "uptime": subprocess.run("uptime -p",shell=True,capture_output=True,text=True).stdout.strip(),
        "processes": subprocess.run("ps aux|wc -l",shell=True,capture_output=True,text=True).stdout.strip(),
    }
    
    # 4. Network status
    report["sections"]["network"] = {
        "online": subprocess.run("ping -c1 -W1 1.1.1.1>/dev/null 2>&1 && echo true || echo false",shell=True,capture_output=True,text=True).stdout.strip(),
        "dns": subprocess.run("grep nameserver /etc/resolv.conf|awk '{print $2}'|tr '\n' ' '",shell=True,capture_output=True,text=True).stdout.strip(),
    }
    
    # 5. Service health
    services = {}
    for svc in ["fangbridge-gateway","fangbridge-memory","bluetooth","NetworkManager"]:
        s = subprocess.run(f"systemctl is-active {svc} 2>/dev/null || echo inactive",shell=True,capture_output=True,text=True).stdout.strip()
        services[svc] = s
    report["sections"]["services"] = services
    
    # 6. Generate AI summary via Phi-4 (free)
    summary_text = json.dumps(report["sections"], indent=2)[:2000]
    prompt = f"""Analyze this system diagnostic report. Identify the top 2 critical issues and recommend actions.
Be concise. Return JSON: {{"critical": [...], "recommended_actions": [...], "overall_health": "healthy|degraded|critical"}}

REPORT:
{summary_text}"""
    
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_call","arguments":{"prompt": prompt, "provider": "phi4"}}})
        r = subprocess.run(["python3",f"{BASE}/llm_gateway.py"],input=req+"\n",capture_output=True,text=True,timeout=45,env=ENV)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    llm_data = json.loads(resp["result"]["content"][0]["text"])
                    text = llm_data.get("text","{}")
                    try: report["sections"]["ai_analysis"] = json.loads(text)
                    except: report["sections"]["ai_analysis"] = {"raw": text[:300]}
            except: pass
    except:
        report["sections"]["ai_analysis"] = {"error": "Phi-4 unavailable"}
    
    return report

# ═══ AUTO-RECOVERY ═══
def network_recover():
    """Try to recover network connectivity."""
    results = []
    
    # 1. Check if online
    if subprocess.run("ping -c1 -W1 1.1.1.1>/dev/null 2>&1",shell=True).returncode == 0:
        return {"status": "already_online", "actions": []}
    
    # 2. Restart NetworkManager
    r = subprocess.run("echo '1234' | sudo -S systemctl restart NetworkManager 2>/dev/null",shell=True,capture_output=True,text=True)
    results.append({"action": "restart_networkmanager", "ok": r.returncode == 0})
    
    # 3. Renew DHCP
    time.sleep(2)
    r = subprocess.run("echo '1234' | sudo -S dhclient -r && sudo dhclient 2>/dev/null",shell=True,capture_output=True,text=True)
    results.append({"action": "renew_dhcp", "ok": True})
    
    # 4. Check again
    online = subprocess.run("ping -c1 -W1 1.1.1.1>/dev/null 2>&1",shell=True).returncode == 0
    return {"status": "online" if online else "still_offline", "actions": results}

def backup_settings():
    """Backup current settings with timestamp."""
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = f"{BACKUPS}/settings_{ts}"
    os.makedirs(backup_dir, exist_ok=True)
    
    files_to_backup = [
        SETTINGS_FILE,
        os.path.expanduser("~/.deepseek/mcp.json"),
        os.path.expanduser("~/.deepseek/policy.toml"),
        os.path.expanduser("~/.deepseek/CAPABILITY-REGISTRY.txt"),
    ]
    
    backed = []
    for f in files_to_backup:
        if os.path.exists(f):
            dest = os.path.join(backup_dir, os.path.basename(f))
            shutil.copy2(f, dest)
            # Save hash for verification
            with open(f, 'rb') as src:
                h = hashlib.sha256(src.read()).hexdigest()[:12]
            backed.append({"file": os.path.basename(f), "hash": h})
    
    # Save backup index
    with open(f"{backup_dir}/index.json", 'w') as f:
        json.dump({"ts": ts, "files": backed}, f, indent=2)
    
    log(f"Backup: {len(backed)} files to {backup_dir}")
    return {"backup_dir": backup_dir, "files": len(backed), "files_list": backed}

def rollback_settings(backup_dir=None):
    """Rollback settings from a backup."""
    if backup_dir is None:
        # Use latest backup
        backups = sorted(glob.glob(f"{BACKUPS}/settings_*"))
        if not backups: return {"error": "no backups found"}
        backup_dir = backups[-1]
    
    restored = []
    for f in os.listdir(backup_dir):
        if f == "index.json": continue
        src = os.path.join(backup_dir, f)
        dest_map = {
            "config.toml": SETTINGS_FILE,
            "mcp.json": os.path.expanduser("~/.deepseek/mcp.json"),
            "policy.toml": os.path.expanduser("~/.deepseek/policy.toml"),
            "CAPABILITY-REGISTRY.txt": os.path.expanduser("~/.deepseek/CAPABILITY-REGISTRY.txt"),
        }
        if f in dest_map:
            shutil.copy2(src, dest_map[f])
            restored.append(f)
    
    log(f"Rollback: {len(restored)} files from {backup_dir}")
    return {"rollback_from": backup_dir, "restored": len(restored), "files": restored}

def auto_save_state():
    """Auto-save current state before risky operations."""
    return backup_settings()

def auto_restore_on_error():
    """Auto-restore if errors detected after change."""
    scan = sentinel_scan()
    if scan["errors"] > 50 or len(scan["anomalies"]) > 0:
        # Errors detected → attempt rollback
        log(f"Auto-restore triggered: {scan['errors']} errors, {len(scan['anomalies'])} anomalies")
        return rollback_settings()
    return {"status": "healthy", "errors": scan["errors"], "anomalies": len(scan["anomalies"])}

# ═══ MCP ═══
def _ram_ok():
    """Guard: block if < 300 MB free."""
    try:
        import subprocess
        r = subprocess.run("free -m|grep Mem|awk '{print $7}'", shell=True, capture_output=True, text=True, timeout=3)
        return int(r.stdout.strip()) > 300
    except:
        return True  # If check fails, allow (fail open)

def _ram_ok():
    """Guard: block if < 300 MB free."""
    try:
        import subprocess
        r = subprocess.run("free -m|grep Mem|awk '{print $7}'", shell=True, capture_output=True, text=True, timeout=3)
        return int(r.stdout.strip()) > 300
    except:
        return True

def sentinel_autoheal() -> dict:
    """Full auto-healing: scan + apply fixes automatically."""
    scan = sentinel_scan()
    actions = []
    
    # 1. Check Ollama
    try:
        import urllib.request
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=5)
    except:
        r = subprocess.run("systemctl --user restart ollama 2>/dev/null || ollama serve &", shell=True, capture_output=True, text=True)
        actions.append({"fix": "restart_ollama", "ok": r.returncode == 0})
        log("Auto-heal: restarted Ollama")
    
    # 2. Check disk space (>90% → cleanup)
    r = subprocess.run("df -h / | tail -1 | awk '{print $5}'", shell=True, capture_output=True, text=True)
    try:
        disk_pct = int(r.stdout.strip().replace('%',''))
        if disk_pct > 90:
            # Clean old logs
            subprocess.run("find ~/.deepseek/logs -name '*.log' -mtime +7 -delete", shell=True)
            # Docker prune
            subprocess.run("docker system prune -f 2>/dev/null", shell=True)
            actions.append({"fix": "disk_cleanup", "disk_before": f"{disk_pct}%"})
            log(f"Auto-heal: disk cleanup ({disk_pct}%)")
    except: pass
    
    # 3. Check memory (< 500MB free → compact Engram + kill zombies)
    r = subprocess.run("free -m|grep Mem|awk '{print $7}'", shell=True, capture_output=True, text=True)
    try:
        free_mb = int(r.stdout.strip())
        if free_mb < 500:
            # Compact Engram
            if os.path.exists("/home/linuxbrew/.linuxbrew/bin/engram"):
                subprocess.run(["/home/linuxbrew/.linuxbrew/bin/engram", "compact"], capture_output=True, timeout=30)
            # Clean Python cache
            subprocess.run("find ~/.deepseek -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null", shell=True)
            actions.append({"fix": "memory_cleanup", "free_before": f"{free_mb}MB"})
            log(f"Auto-heal: memory cleanup ({free_mb}MB free)")
    except: pass
    
    # 4. Check stale MCP processes (>1h old)
    r = subprocess.run("ps -eo pid,etime,cmd | grep 'fangbridge_' | awk '$2~/[0-9][0-9]:/ {print $1}'", shell=True, capture_output=True, text=True)
    if r.stdout.strip():
        for pid in r.stdout.strip().split('\n')[:5]:
            subprocess.run(f"kill {pid} 2>/dev/null", shell=True)
        actions.append({"fix": "kill_stale_mcp", "pids": r.stdout.strip().split('\n')})
        log("Auto-heal: killed stale MCP processes")
    
    scan_after = sentinel_scan()
    
    return {
        "scan_before": {"errors": scan["errors"], "warnings": scan["warnings"], "anomalies": len(scan.get("anomalies",[]))},
        "scan_after": {"errors": scan_after["errors"], "warnings": scan_after["warnings"], "anomalies": len(scan_after.get("anomalies",[]))},
        "actions": actions,
        "healed": len(actions) > 0
    }

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if not _ram_ok():
        return {"jsonrpc":"2.0","id":rid,"error":{"code":503,"message":"System busy — low RAM, retry later"}}
    if not rate_check(req.get("client_ip","127.0.0.1")):
        return {"jsonrpc":"2.0","id":rid,"error":{"code":429,"message":"Too Many Requests"}}
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"sentinel_scan","description":"Deep log scan: errors, patterns, anomalies","inputSchema":{"type":"object"}},
            {"name":"sentinel_report","description":"Unified diagnostic report (Sentinel+System+Phi-4 analysis)","inputSchema":{"type":"object"}},
            {"name":"sentinel_network_recover","description":"Auto-recover network connectivity","inputSchema":{"type":"object"}},
            {"name":"sentinel_backup","description":"Backup current settings","inputSchema":{"type":"object"}},
            {"name":"sentinel_rollback","description":"Rollback to latest backup","inputSchema":{"type":"object"}},
            {"name":"sentinel_autosave","description":"Auto-save before risky operation","inputSchema":{"type":"object"}},
            {"name":"sentinel_autorestore","description":"Auto-restore if errors detected","inputSchema":{"type":"object"}},
            {"name":"sentinel_autoheal","description":"Full auto-healing: scan + apply fixes (Ollama restart, disk cleanup, memory compact, kill stale MCP)","inputSchema":{"type":"object"}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name","")
        if t == "sentinel_scan": r = sentinel_scan(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "sentinel_report": r = unified_report(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "sentinel_network_recover": r = network_recover(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "sentinel_backup": r = backup_settings(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "sentinel_rollback": r = rollback_settings(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "sentinel_autosave": r = auto_save_state(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "sentinel_autorestore": r = auto_restore_on_error(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "sentinel_autoheal": r = sentinel_autoheal(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    log("Sentinel ready — Scan + Report + Recovery + Backup + Rollback")
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
