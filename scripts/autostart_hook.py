#!/usr/bin/env python3
"""FangBridge Auto-Start Hook — ensures idle detector is running.
Called by: DeepSeek TUI post-turn hook, FangBridge WebUI startup, systemd timer.
"""
import os
import subprocess
import sys

SERVICE = "fangbridge-idle.service"

def ensure_idle_detector():
    """Start idle detector if not already running."""
    try:
        # Check if already running
        r = subprocess.run(
            ["systemctl", "--user", "is-active", SERVICE],
            capture_output=True, text=True, timeout=5)

        if r.stdout.strip() == "active":
            return {"status": "already_running", "service": SERVICE}

        # Start it
        subprocess.run(
            ["systemctl", "--user", "start", SERVICE],
            capture_output=True, text=True, timeout=10)

        return {"status": "started", "service": SERVICE}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def ensure_ollama():
    """Ensure Ollama is running."""
    try:
        r = subprocess.run(
            ["systemctl", "--user", "is-active", "ollama"],
            capture_output=True, text=True, timeout=5)
        return r.stdout.strip() == "active"
    except Exception:
        return False

if __name__ == "__main__":
    # Reload systemd in case service file is new
    subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, timeout=5)

    result = ensure_idle_detector()
    ollama_ok = ensure_ollama()

    print(f"Idle detector: {result['status']}")
    print(f"Ollama: {'online' if ollama_ok else 'offline'}")

    # Also log to FangBridge memory
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        mem.store_l0(f"[autostart] Idle detector: {result['status']}, Ollama: {'on' if ollama_ok else 'off'}", agent="system")
    except Exception:
        pass
