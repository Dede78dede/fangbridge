#!/usr/bin/env python3
"""FangBridge Idle Detector — avvia l'orchestrator dopo 10 minuti di inattività."""
import json
import os
import subprocess
import time
from datetime import datetime

IDLE_THRESHOLD = 600  # 10 minuti
CHECK_INTERVAL = 60    # controlla ogni minuto
REPORT_DIR = os.path.expanduser("~/.deepseek/logs/reports")
ORCHESTRATOR = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_orchestrator.py")

os.makedirs(REPORT_DIR, exist_ok=True)

def get_cpu_idle() -> float:
    """Get CPU idle percentage (100 = completamente idle)."""
    try:
        with open("/proc/stat") as f:
            line = f.readline()
        parts = line.split()
        # user, nice, system, idle, iowait, irq, softirq, steal
        idle = int(parts[4])
        total = sum(int(p) for p in parts[1:])
        return (idle / total) * 100 if total > 0 else 0
    except Exception:
        return 0

def is_user_active() -> bool:
    """Check if user is active (terminal input, browser, etc.)."""
    try:
        # Check if any process is using significant CPU (user activity proxy)
        r = subprocess.run(
            "ps aux --no-headers | awk '$3>5.0 {print $11}' | head -3",
            shell=True, capture_output=True, text=True, timeout=5)
        heavy_procs = [l.strip() for l in r.stdout.strip().split('\n') if l.strip()]
        # Filter out known background processes
        bg_procs = ['ollama', 'python3', 'systemd', 'kworker']
        active = [p for p in heavy_procs if not any(bg in p for bg in bg_procs)]
        return len(active) > 0
    except Exception:
        return False

def get_last_input_time() -> float:
    """Get time since last user input (keyboard/mouse)."""
    try:
        # Check modification time of terminal history
        history_files = [
            os.path.expanduser("~/.bash_history"),
            os.path.expanduser("~/.deepseek/logs/tui-*.log"),
        ]
        import glob
        latest = 0
        for pattern in history_files:
            for f in glob.glob(pattern):
                mtime = os.path.getmtime(f)
                if mtime > latest:
                    latest = mtime
        return time.time() - latest if latest > 0 else 99999
    except Exception:
        return 0

def run_orchestrator() -> dict:
    """Run the orchestrator and return results."""
    print(f"\n{'='*60}")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] IDLE DETECTED — Starting orchestrator...")
    print(f"{'='*60}\n")

    try:
        env = os.environ.copy()
        env["PYTHONPATH"] = os.path.expanduser("~/.deepseek/src")
        r = subprocess.run(
            ["timeout", "600", "python3", ORCHESTRATOR, "--orchestrate"],
            capture_output=True, text=True, timeout=620, env=env)

        result = {}
        for line in r.stdout.strip().split('\n'):
            try:
                result = json.loads(line)
            except Exception: pass

        if r.stderr:
            print(f"STDERR: {r.stderr[:500]}")

        return result
    except subprocess.TimeoutExpired:
        return {"error": "orchestrator timeout (>10 min)"}
    except Exception as e:
        return {"error": str(e)}

def write_report(result: dict):
    """Write end-of-cycle report."""
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    report_path = f"{REPORT_DIR}/idle_cycle_{timestamp}.json"

    report = {
        "timestamp": timestamp,
        "cycle_duration_s": result.get("elapsed_s", 0),
        "mode": result.get("mode", "unknown"),
        "tasks_completed": result.get("tasks_completed", 0),
        "results": result.get("results", {}),
        "token_cost": 0,
    }

    with open(report_path, 'w') as f:
        json.dump(report, f, indent=2)

    # Also write a summary
    summary_path = f"{REPORT_DIR}/latest_summary.txt"
    with open(summary_path, 'w') as f:
        f.write("FangBridge Idle Cycle Report\n")
        f.write(f"{'='*40}\n")
        f.write(f"Time: {timestamp}\n")
        f.write(f"Duration: {result.get('elapsed_s', 0)}s\n")
        f.write(f"Tasks: {result.get('tasks_completed', 0)} completed\n")

        if 'results' in result:
            for task, data in result['results'].items():
                status = "✅" if 'error' not in str(data) else "⚠️"
                f.write(f"  {status} {task}: {str(data)[:100]}\n")

        f.write("\nToken cost: $0.00 (all local)\n")

    print(f"\n📄 Report: {report_path}")
    print(f"📄 Summary: {summary_path}")

def main():
    print("=== FangBridge Idle Detector ===")
    print(f"Threshold: {IDLE_THRESHOLD}s (10 min)")
    print(f"PID: {os.getpid()}")
    print()

    idle_start = None
    cycle_count = 0

    while True:
        cpu_idle = get_cpu_idle()
        user_active = is_user_active()
        input_idle = get_last_input_time()

        is_idle = (cpu_idle > 80 and not user_active and input_idle > IDLE_THRESHOLD)

        now = datetime.now().strftime("%H:%M:%S")

        if is_idle:
            if idle_start is None:
                idle_start = time.time()

            idle_duration = time.time() - idle_start
            remaining = IDLE_THRESHOLD - idle_duration

            if idle_duration >= IDLE_THRESHOLD:
                # 10 min reached — run orchestrator!
                print(f"[{now}] ⚡ 10 min idle reached — running orchestrator...")
                result = run_orchestrator()
                write_report(result)
                cycle_count += 1
                idle_start = None  # Reset after cycle
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Cycle #{cycle_count} complete. Resuming idle detection...\n")
            else:
                print(f"[{now}] 😴 Idle: {int(idle_duration)}s / {IDLE_THRESHOLD}s "
                      f"(CPU: {cpu_idle:.0f}%, Input idle: {int(input_idle)}s)   ", end='\r')
        else:
            if idle_start is not None:
                print(f"\n[{now}] 👋 Activity detected — idle reset ({int(time.time() - idle_start)}s was accumulated)")
            idle_start = None

        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()
