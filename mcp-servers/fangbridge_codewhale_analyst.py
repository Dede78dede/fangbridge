#!/usr/bin/env python3
"""
FangBridge CodeWhale Analyst — Analisi log autonoma per 8 ore.
Ogni ora: raccoglie log → CodeWhale exec → salva insights.
Il TUI legge codewhale_insights.json nel briefing.
"""
import os, subprocess, json, time, glob
from datetime import datetime

LOGS_DIR = os.path.expanduser("~/.deepseek/logs")
INSIGHTS_FILE = os.path.expanduser("~/.deepseek/data/codewhale_insights.json")
MAX_RUNTIME_HOURS = 8
INTERVAL_SECONDS = 3600  # 1 ora

def collect_logs(max_lines=200):
    """Raccogli le ultime righe da tutti i log."""
    all_logs = []
    log_files = glob.glob(f"{LOGS_DIR}/**/*.log", recursive=True) + glob.glob(f"{LOGS_DIR}/*.log")
    for log_file in log_files[-5:]:  # Ultimi 5 file
        if os.path.getsize(log_file) > 5_000_000: continue
        try:
            with open(log_file, errors='ignore') as f:
                lines = f.readlines()[-max_lines:]
            all_logs.append(f"\n=== {os.path.basename(log_file)} ===\n{''.join(lines[-50:])}")
        except: pass
    return '\n'.join(all_logs)[:4000]  # Max 4000 chars per CodeWhale

def analyze_with_codewhale(logs_text):
    """Chiama CodeWhale per analizzare i log."""
    if not logs_text.strip():
        return {"error": "No logs to analyze"}
    
    prompt = f"""Analyze these FangBridge logs for errors, patterns, anomalies, and health issues. 
Keep it concise — focus on actionable findings.

LOGS:
{logs_text}

Return your analysis as JSON with these keys:
- errors_found: list of specific errors
- patterns: recurring patterns noticed
- health: overall health (ok/warning/critical)
- recommendations: list of suggested actions"""

    try:
        r = subprocess.run(
            ["codewhale", "exec", prompt],
            capture_output=True, text=True, timeout=120
        )
        return {
            "timestamp": datetime.now().isoformat(),
            "exit_code": r.returncode,
            "analysis": r.stdout[:2000],
            "stderr": r.stderr[:200],
        }
    except subprocess.TimeoutExpired:
        return {"error": "CodeWhale timeout (120s)", "timestamp": datetime.now().isoformat()}
    except FileNotFoundError:
        return {"error": "codewhale not in PATH. Install: curl ... | bash", "timestamp": datetime.now().isoformat()}
    except Exception as e:
        return {"error": str(e)[:200], "timestamp": datetime.now().isoformat()}

def run_analysis_loop():
    """Loop per MAX_RUNTIME_HOURS ore, analisi ogni INTERVAL_SECONDS."""
    insights = []
    start_time = time.time()
    end_time = start_time + (MAX_RUNTIME_HOURS * 3600)
    
    print(f"[codewhale-analyst] Starting {MAX_RUNTIME_HOURS}h analysis loop, every {INTERVAL_SECONDS}s")
    
    iteration = 0
    while time.time() < end_time:
        iteration += 1
        print(f"[codewhale-analyst] Iteration {iteration}/{MAX_RUNTIME_HOURS} at {datetime.now().strftime('%H:%M:%S')}")
        
        # Collect and analyze
        logs = collect_logs()
        result = analyze_with_codewhale(logs)
        insights.append(result)
        
        # Save incrementally
        with open(INSIGHTS_FILE, 'w') as f:
            json.dump({"iterations": len(insights), "started": datetime.fromtimestamp(start_time).isoformat(), "latest": result, "history": insights}, f, indent=2)
        
        # Sleep until next interval (exit early if past end_time)
        remaining = end_time - time.time()
        if remaining > INTERVAL_SECONDS:
            time.sleep(INTERVAL_SECONDS)
        elif remaining > 0:
            time.sleep(remaining)
            break
        else:
            break
    
    print(f"[codewhale-analyst] Completed {iteration} iterations in {MAX_RUNTIME_HOURS}h")
    return insights

if __name__ == "__main__":
    run_analysis_loop()
