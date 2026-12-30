# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Predictive Engine — Zero-cost anomaly detection.
Monitors disk trends, service health, log patterns.
Alerts BEFORE problems occur (not after).
Also records causal traces in Memory v6.
"""
import glob
import json
import os
import subprocess
import sys
import time

from fangbridge_rate_limiter import rate_check

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
LOGS = os.path.expanduser("~/.deepseek/logs")
HISTORY = os.path.expanduser("~/.deepseek/data/predictive_history.json")
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")

def log(msg): print(f"[predict] {msg}", file=sys.stderr)

def load_history():
    if os.path.exists(HISTORY):
        try:
            with open(HISTORY) as f: return json.load(f)
        except: pass
    return {"disk": [], "ram": [], "alerts": []}

def save_history(h):
    with open(HISTORY, 'w') as f: json.dump(h, f, indent=2)

# ═══ DISK TREND ═══
def check_disk():
    """Check disk usage and predict exhaustion."""
    r = subprocess.run(["df", "/"], shell=False, capture_output=True, text=True)
    lines = r.stdout.splitlines()
    fields = lines[-1].split() if lines else []
    pct_text = fields[4] if len(fields) > 4 else ""
    pct = int(pct_text.replace("%", ""))

    history = load_history()
    history["disk"].append({"ts": time.time(), "pct": pct})
    if len(history["disk"]) > 100: history["disk"] = history["disk"][-100:]

    # Trend: last 24h
    recent = [d for d in history["disk"] if time.time() - d["ts"] < 86400]
    trend = "stable"
    if len(recent) >= 3:
        deltas = [recent[i+1]["pct"] - recent[i]["pct"] for i in range(len(recent)-1)]
        avg_delta = sum(deltas) / len(deltas)
        if avg_delta > 1: trend = "growing_fast"
        elif avg_delta > 0.3: trend = "growing_slow"
        elif avg_delta < -1: trend = "shrinking"

    # Alert levels
    alert = None
    if pct > 95: alert = "CRITICAL: Disk at {pct}% — clean now!"
    elif pct > 90: alert = "WARNING: Disk at {pct}% — growing trend"
    elif pct > 85 and trend == "growing_fast": alert = "PREDICTIVE: Disk will hit 95% within days"

    result = {"disk_pct": pct, "trend": trend, "alert": alert, "samples": len(recent)}

    if alert:
        history["alerts"].append({"ts": time.time(), "type": "disk", "msg": alert})

    save_history(history)
    return result

# ═══ RAM TREND ═══
def check_ram():
    """Check RAM and predict OOM."""
    r = subprocess.run(["free"], shell=False, capture_output=True, text=True)
    mem_line = next((line for line in r.stdout.splitlines() if "Mem" in line), "")
    fields = mem_line.split()
    if len(fields) < 3 or float(fields[1]) == 0:
        pct_text = ""
    else:
        pct_text = f"{float(fields[2]) / float(fields[1]) * 100:.0f}"
    pct = int(pct_text)

    history = load_history()
    history["ram"].append({"ts": time.time(), "pct": pct})
    if len(history["ram"]) > 100: history["ram"] = history["ram"][-100:]

    alert = None
    if pct > 90: alert = "CRITICAL: RAM at {pct}% — OOM risk!"
    elif pct > 80: alert = "WARNING: RAM at {pct}%"

    if alert:
        history["alerts"].append({"ts": time.time(), "type": "ram", "msg": alert})

    save_history(history)
    return {"ram_pct": pct, "alert": alert}

# ═══ LOG SCANNER (Sentinel-like) ═══
def check_logs():
    """Scan logs for errors, failures, critical patterns."""
    findings = []

    for log_file in glob.glob(f"{LOGS}/*.log"):
        name = os.path.basename(log_file)
        try:
            with open(log_file) as f:
                lines = f.readlines()[-200:]  # Last 200 lines
                errors = [l for l in lines if any(w in l.lower() for w in ["error","fail","critical","timeout","crash"])]
                if errors:
                    findings.append({"file": name, "errors": len(errors), "latest": errors[-1].strip()[:200]})
        except: pass

    alert = None
    total_errors = sum(f["errors"] for f in findings)
    if total_errors > 50: alert = f"CRITICAL: {total_errors} errors in logs"
    elif total_errors > 10: alert = f"WARNING: {total_errors} errors in logs"

    return {"scanned": len(glob.glob(f"{LOGS}/*.log")), "total_errors": total_errors, "findings": findings, "alert": alert}

# ═══ CAUSAL TRACE ═══
def record_cause_effect(cause, effect):
    """Save cause→effect link in Memory v6 for causal reasoning."""
    content = f"CAUSE: {cause[:200]} → EFFECT: {effect[:200]}"
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory_store","arguments":{"content": content, "collection": "observation", "tags": ["causal-trace", "predictive"]}}})
        r = subprocess.run(["python3",f"{BASE}/fangbridge_memory.py"],input=req+"\n",capture_output=True,text=True,timeout=15,
                          env={**os.environ,"GEMINI_API_KEY":GEM_KEY})
        if '"result"' in r.stdout:
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        data = json.loads(resp["result"]["content"][0]["text"])
                        return {"stored": True, "id": data.get("id")}
                except: pass
    except: pass
    return {"stored": False}

def causal_query(question):
    """Search memory for cause-effect patterns."""
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory_search","arguments":{"query": f"CAUSE: {question}", "top_k": 5}}})
        r = subprocess.run(["python3",f"{BASE}/fangbridge_memory.py"],input=req+"\n",capture_output=True,text=True,timeout=15,
                          env={**os.environ,"GEMINI_API_KEY":GEM_KEY})
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    results = json.loads(resp["result"]["content"][0]["text"])
                    return [{"content": m["content"], "score": m["score"]} for m in results[:5]]
            except: pass
    except: pass
    return []

# ═══ FULL PREDICTIVE SCAN ═══
def full_scan():
    """Run all predictive checks and return report."""
    disk = check_disk()
    ram = check_ram()
    logs = check_logs()

    alerts = [a for a in [disk.get("alert"), ram.get("alert"), logs.get("alert")] if a]

    # Record cause-effect for any alerts
    if alerts:
        for alert in alerts:
            record_cause_effect("Predictive scan detected issue", alert)

    return {"disk": disk, "ram": ram, "logs": logs, "alerts_count": len(alerts), "alerts": alerts}

# ═══ MCP ═══
def _ram_ok():
    """Guard: block if < 300 MB free."""
    try:
        import subprocess
        r = subprocess.run(
            ["free", "-m"], shell=False, capture_output=True, text=True, timeout=3
        )
        mem_line = next((line for line in r.stdout.splitlines() if "Mem" in line), "")
        fields = mem_line.split()
        return int(fields[6] if len(fields) > 6 else "") > 300
    except:
        return True  # If check fails, allow (fail open)

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if not _ram_ok():
        return {"jsonrpc":"2.0","id":rid,"error":{"code":503,"message":"System busy — low RAM, retry later"}}
    if not rate_check(req.get("client_ip","127.0.0.1")):
        return {"jsonrpc":"2.0","id":rid,"error":{"code":429,"message":"Too Many Requests"}}
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"predictive_scan","description":"Full predictive scan: disk trend + RAM + logs (0 token)","inputSchema":{"type":"object"}},
            {"name":"predictive_disk","description":"Disk usage trend and exhaustion forecast","inputSchema":{"type":"object"}},
            {"name":"predictive_ram","description":"RAM usage and OOM prediction","inputSchema":{"type":"object"}},
            {"name":"predictive_logs","description":"Scan logs for errors and patterns","inputSchema":{"type":"object"}},
            {"name":"causal_trace","description":"Save cause→effect link in memory","inputSchema":{"type":"object","properties":{"cause":{"type":"string"},"effect":{"type":"string"}},"required":["cause","effect"]}},
            {"name":"causal_query","description":"Query cause-effect patterns from memory","inputSchema":{"type":"object","properties":{"question":{"type":"string"}},"required":["question"]}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name",""); a = p.get("arguments",{})
        if t == "predictive_scan": r = full_scan(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "predictive_disk": r = check_disk(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "predictive_ram": r = check_ram(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "predictive_logs": r = check_logs(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "causal_trace": r = record_cause_effect(a["cause"], a["effect"]); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "causal_query": r = causal_query(a["question"]); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    log("Predictive Engine ready — Disk trend + RAM forecast + Log scanner + Causal trace")
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
