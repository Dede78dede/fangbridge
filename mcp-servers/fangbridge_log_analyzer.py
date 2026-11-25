#!/usr/bin/env python3
"""FangBridge Log Analyzer — Pattern learning da log. 0€, ~50 MB RAM."""
import os, re, json, sqlite3, time
from collections import Counter

LOGS_DIR = os.path.expanduser("~/.deepseek/logs")
RULES_DB = os.path.expanduser("~/.deepseek/data/adaptive_rules.db")

PATTERNS = {
    "timeout": r"(?:timeout|timed out|TimeoutExpired)",
    "connection": r"(?:connection refused|ConnectionError|NetworkError|reset by peer)",
    "permission": r"(?:permission denied|EACCES|not allowed)",
    "crash": r"(?:segfault|SIGSEGV|core dump|traceback|panic)",
    "memory": r"(?:out of memory|OOM|MemoryError|cannot allocate)",
    "disk": r"(?:no space left|ENOSPC|disk full)",
    "api_error": r"(?:HTTP [45]\d{2}|rate limit|quota exceeded|API error)",
}

def analyze_logs():
    findings = {"scanned": 0, "patterns": {}, "new_rules": 0}
    
    if not os.path.exists(LOGS_DIR):
        return findings
    
    for root, dirs, files in os.walk(LOGS_DIR):
        for fname in files:
            if not fname.endswith(('.log', '.txt')): continue
            fpath = os.path.join(root, fname)
            if os.path.getsize(fpath) > 5_000_000: continue
            
            findings["scanned"] += 1
            try:
                with open(fpath, errors='ignore') as f:
                    lines = f.readlines()[-500:]
                
                for line in lines:
                    for pname, pattern in PATTERNS.items():
                        if re.search(pattern, line, re.IGNORECASE):
                            findings["patterns"][pname] = findings["patterns"].get(pname, 0) + 1
            except: pass
    
    # Generate adaptive rules
    if os.path.exists(RULES_DB):
        conn = sqlite3.connect(RULES_DB)
        for pname, count in findings["patterns"].items():
            if count >= 3:
                rule_condition = pname.replace("_", " ")
                exists = conn.execute("SELECT id FROM adaptive_rules WHERE condition=?", (rule_condition,)).fetchone()
                if not exists:
                    action = {
                        "timeout": "retry_with_fallback", "connection": "switch_provider",
                        "permission": "check_permissions", "crash": "restart_service",
                        "memory": "free_chrome_ram", "disk": "cleanup_logs",
                        "api_error": "switch_to_free_provider",
                    }.get(pname, "log_and_alert")
                    conn.execute("INSERT INTO adaptive_rules(condition,action,priority,confidence,created) VALUES(?,?,?,?,?)",
                                (rule_condition, action, 2, min(0.8, count/10), time.time()))
                    findings["new_rules"] += 1
        conn.commit(); conn.close()
    
    return findings

if __name__ == "__main__":
    r = analyze_logs()
    print(f"[log-analyzer] Scanned {r['scanned']} files, patterns: {dict(list(r['patterns'].items())[:5])}, new rules: {r['new_rules']}")
