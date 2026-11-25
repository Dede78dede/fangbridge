#!/usr/bin/env python3
"""
FangBridge Background Services Launcher.
Avvia tutti i 5 servizi background in processi separati (0€).
Chiamato automaticamente dal pre-turn hook all'avvio del TUI.
I servizi girano in background senza bloccare il TUI.
"""
import subprocess, os, sys, time

SERVICES = [
    ("self-healing", "fangbridge_self_healing.py", "Auto-repair services/RAM/logs"),
    ("provider-health", "fangbridge_provider_health.py", "Ping LLM providers"),
    ("cache-warmer", "fangbridge_cache_warmer.py", "Pre-embed skills"),
    ("log-analyzer", "fangbridge_log_analyzer.py", "Pattern learning from logs"),
    ("quota-optimizer", "fangbridge_quota_optimizer.py", "Maximize free quotas"),
]

BASE = os.path.dirname(os.path.abspath(__file__))

def start_all(once: bool = True):
    """Start all background services. If once=True, runs once and exits."""
    started = []
    for name, script, desc in SERVICES:
        script_path = os.path.join(BASE, script)
        if not os.path.exists(script_path):
            print(f"  ❌ {name}: {script} not found")
            continue
        
        try:
            # Detach process: run in background, no output to TUI
            subprocess.Popen(
                ["python3", script_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,  # Detach from TUI process
            )
            if not once:
                print(f"  ✅ {name}: {desc} [background]")
            started.append(name)
        except Exception as e:
            print(f"  ❌ {name}: {str(e)[:60]}")
    
    if once:
        print(f"[fangbridge-bg] {len(started)} services launched in background")
    
    return started

def status():
    """Check if services are running."""
    for name, script, desc in SERVICES:
        r = subprocess.run(f"pgrep -f {script} | wc -l", shell=True, capture_output=True, text=True, timeout=5)
        count = int(r.stdout.strip() or 0)
        print(f"  {'✅' if count > 0 else '❌'} {name}: {count} instances")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "status":
        status()
    else:
        start_all(once=True)
