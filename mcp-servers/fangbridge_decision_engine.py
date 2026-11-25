#!/usr/bin/env python3
"""
FangBridge Decision Engine — Analizza lo stato del sistema e suggerisce azioni autonome.
Combina: sentinel errors, provider quality, quota status, skill trends, memory rules.
Output: decisioni prioritarie che il TUI può eseguire automaticamente.
0€, ~10 MB RAM.
"""
import json, os, time, subprocess
from collections import defaultdict

STATE_FILE = os.path.expanduser("~/.deepseek/data/decision_state.json")
HISTORY_FILE = os.path.expanduser("~/.deepseek/data/decision_history.json")

def gather_state() -> dict:
    """Raccogli tutti i dati di stato rilevanti per prendere decisioni."""
    state = {"ts": time.time(), "alerts": [], "suggestions": [], "risks": []}
    
    # 0. Load capabilities first (cheapest, always works)
    try:
        caps_file = os.path.expanduser("~/.deepseek/data/capabilities.json")
        if os.path.exists(caps_file):
            with open(caps_file) as f:
                state["capabilities"] = json.load(f)
        else:
            state["capabilities"] = {"mode": "UNKNOWN", "network": False, "ollama": {"ok": False}, "pay_api": False}
    except:
        state["capabilities"] = {"mode": "UNKNOWN"}
    
    # 1. Sentinel errors
    try:
        sentinel_file = os.path.expanduser("~/.deepseek/logs/sentinel.log")
        if os.path.exists(sentinel_file):
            with open(sentinel_file) as f:
                lines = f.readlines()[-20:]
            errors = [l for l in lines if 'error' in l.lower() or 'restarted' in l.lower()]
            if errors:
                state["alerts"].append({"severity": "warning", "source": "sentinel", 
                                        "message": f"Recent errors: {len(errors)}", "action": "run sentinel_scan"})
    except: pass
    
    # 2. Provider quality
    try:
        qf = os.path.expanduser("~/.deepseek/data/provider_quality.json")
        with open(qf) as f:
            quality = json.load(f)
        failing = [k for k,v in quality.items() if v.get("failures",0) > 2]
        if failing:
            state["alerts"].append({"severity": "warning", "source": "gateway",
                                    "message": f"Providers with high failures: {failing}", 
                                    "action": "switch routing to healthy providers"})
        # Best provider recommendation
        best = min(quality.items(), key=lambda x: x[1].get("latency_avg", 9999))
        state["suggestions"].append({"type": "routing", "message": f"Fastest provider: {best[0]} ({best[1].get('latency_avg',0)}ms)",
                                     "action": f"route_priority={best[0]}"})
    except: pass
    
    # 3. RAM pressure
    try:
        r = subprocess.run("free -m|grep Mem|awk '{print $7}'", shell=True, capture_output=True, text=True, timeout=3)
        ram_free = int(r.stdout.strip())
        state["resources"] = {"ram_free_mb": ram_free}
        if ram_free < 500:
            state["alerts"].append({"severity": "critical", "source": "system",
                                    "message": f"RAM critically low: {ram_free}MB free", 
                                    "action": "let systemd-oomd handle OOM"})
            state["risks"].append("OOM risk — systemd-oomd will kill Chrome if needed")
        elif ram_free < 1000:
            state["suggestions"].append({"type": "optimization", 
                                         "message": f"RAM moderate: {ram_free}MB free — consider /zero mode",
                                         "action": "enable /zero to reduce API costs"})
    except: pass
    
    # 4. Disk usage
    try:
        r = subprocess.run("df /|tail -1|awk '{print $5}'", shell=True, capture_output=True, text=True, timeout=3)
        disk_pct = int(r.stdout.strip().replace('%',''))
        if disk_pct > 80:
            state["alerts"].append({"severity": "critical", "source": "system",
                                    "message": f"Disk {disk_pct}% full", "action": "run disk janitor"})
    except: pass
    
    # 5. Skill trends
    try:
        cooc = os.path.expanduser("~/.deepseek/data/skill_cooccurrence.json")
        if os.path.exists(cooc):
            with open(cooc) as f:
                matrix = json.load(f)
            top_skills = matrix.get("top", [])[:3]
            state["suggestions"].append({"type": "prefetch",
                                         "message": f"Most used skills: {[s[0] for s in top_skills]}",
                                         "action": "pre-warm these skills in cache"})
    except: pass
    
    # 6. Quota exhaustion risk
    try:
        quota = os.path.expanduser("~/.deepseek/data/quota_optimization.json")
        if os.path.exists(quota):
            with open(quota) as f:
                q = json.load(f)
            for rec in q.get("recommendations", []):
                state["alerts"].append({"severity": "info", "source": "quota", "message": rec})
    except: pass
    
    # 5b. Adaptive rules from log analyzer
    try:
        rules_db = os.path.expanduser("~/.deepseek/data/adaptive_rules.db")
        if os.path.exists(rules_db):
            import sqlite3
            conn = sqlite3.connect(rules_db)
            rows = conn.execute("SELECT condition, action, confidence FROM adaptive_rules WHERE confidence > 0.7 ORDER BY confidence DESC LIMIT 5").fetchall()
            for cond, action, conf in rows:
                state["suggestions"].append({"type": "adaptive_rule", 
                                             "message": f"Rule ({conf:.0%}): {cond} → {action}",
                                             "action": f"apply_rule: {action}"})
            conn.close()
    except: pass
    
    # 6b. System logs (journalctl + dmesg)
    try:
        r = subprocess.run("journalctl --user -n 20 --no-pager 2>/dev/null | grep -i -E 'error|fail|warn|oom|killed' | tail -5", 
                          shell=True, capture_output=True, text=True, timeout=5)
        if r.stdout.strip():
            state["alerts"].append({"severity": "warning", "source": "journalctl", 
                                    "message": f"System log errors: {r.stdout.strip()[:200]}", "action": "check journalctl for details"})
        r2 = subprocess.run("dmesg 2>/dev/null | grep -i -E 'error|fail|oom' | tail -3", 
                           shell=True, capture_output=True, text=True, timeout=5)
        if r2.stdout.strip():
            state["alerts"].append({"severity": "info", "source": "dmesg",
                                    "message": f"Kernel: {r2.stdout.strip()[:200]}"})
    except: pass
    
    # 7. Zero-cost mode check
    try:
        zero = os.path.expanduser("~/.deepseek/data/zero_cost_mode.json")
        with open(zero) as f:
            z = json.load(f)
        state["zero_cost"] = z.get("enabled", False)
        if not z.get("enabled", False):
            state["suggestions"].append({"type": "cost", 
                                         "message": "Zero-cost mode OFF — enable /zero to save costs",
                                         "action": "run zero_cost_toggle(enable=True)"})
    except: pass
    
    # Save state
    with open(STATE_FILE, 'w') as f:
        json.dump(state, f, indent=2)
    
    return state

def decide() -> dict:
    """Prendi decisioni basate sullo stato corrente."""
    state = gather_state()
    
    decisions = []
    
    # Critical alerts → immediate action
    critical = [a for a in state.get("alerts", []) if a.get("severity") == "critical"]
    if critical:
        decisions.append({"priority": "P0", "action": "address_critical_alerts", 
                         "details": critical, "autonomous": True})
    
    # High failure providers → reroute
    if any("high failures" in a.get("message", "") for a in state.get("alerts", [])):
        decisions.append({"priority": "P1", "action": "switch_provider_routing",
                         "autonomous": True, "note": "Degrade failing providers"})
    
    # Low RAM → optimize
    if state.get("resources", {}).get("ram_free_mb", 9999) < 500:
        decisions.append({"priority": "P1", "action": "freeze_chrome_and_cleanup",
                         "autonomous": True})
    
    # Zero-cost available → suggest
    if not state.get("zero_cost", True):
        decisions.append({"priority": "P2", "action": "suggest_zero_cost_mode",
                         "autonomous": False, "note": "Ask user before switching"})
    
    # Top skill not cached → pre-warm
    decisions.append({"priority": "P2", "action": "prewarm_top_skills",
                     "autonomous": True, "note": "Run cache-warmer"})
    
    # Pipeline template match → execute
    try:
        pipes_dir = os.path.expanduser("~/.deepseek/data/pipelines")
        current_skills = [s for s in state.get("skill_detection", {}).get("skills_detected", [])]
        for fname in os.listdir(pipes_dir):
            if fname.endswith('.json'):
                pipe_name = fname.replace('.json','')
                # Match skills to pipeline keywords
                keywords = pipe_name.split('_')
                if any(kw in ' '.join(current_skills).lower() for kw in keywords):
                    decisions.append({"priority": "P2", "action": f"run_pipeline_{pipe_name}",
                                     "autonomous": True, "note": f"Execute pipeline: {pipe_name}"})
    except: pass
    
    result = {
        "ts": time.time(),
        "summary": f"{len(state.get('alerts',[]))} alerts, {len(state.get('suggestions',[]))} suggestions, {len(decisions)} decisions",
        "alerts": state.get("alerts", []),
        "suggestions": state.get("suggestions", []),
        "decisions": decisions,
        "state": state,
    }
    
    # Save decision history
    history = []
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE) as f:
            history = json.load(f)
    history.append({"ts": time.time(), "decisions": len(decisions), "alerts": len(state.get("alerts",[]))})
    if len(history) > 100:
        history = history[-100:]
    with open(HISTORY_FILE, 'w') as f:
        json.dump(history, f, indent=2)
    
    return result

def execute_autonomous(decisions: list) -> dict:
    """Esegui automaticamente le decisioni marcate come autonomous."""
    executed = []
    for d in decisions:
        if not d.get("autonomous"): continue
        
        action = d.get("action", "")
        if action == "freeze_chrome_and_cleanup":
            # Ubuntu 26.04: systemd-oomd handles this natively
            executed.append("systemd-oomd handles Chrome OOM")
        elif action == "prewarm_top_skills":
            subprocess.Popen(["python3", os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_cache_warmer.py")],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            executed.append("launched cache-warmer")
        elif action == "switch_provider_routing":
            subprocess.Popen(["python3", os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_provider_health.py")],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            executed.append("updated provider routing")
    
    return {"executed": len(executed), "actions": executed}

# ═══ MCP Handler ═══
import sys as _s

def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"decision_analyze","description":"Analyze system state and suggest autonomous actions. Returns alerts, suggestions, decisions.",
             "inputSchema":{"type":"object","properties":{}}},
            {"name":"decision_execute","description":"Execute autonomous decisions (freeze Chrome, prewarm cache, switch routing).",
             "inputSchema":{"type":"object","properties":{}}},
            {"name":"decision_history","description":"Show recent decision history.",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}
    if m=="tools/call":
        t=p.get("name",""); a=p.get("arguments",{})
        if t=="decision_analyze":
            r=decide()
        elif t=="decision_execute":
            d=decide()
            r=execute_autonomous(d.get("decisions",[]))
        elif t=="decision_history":
            try:
                with open(HISTORY_FILE) as f: r=json.load(f)
            except: r=[]
        else: return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
