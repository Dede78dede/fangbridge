# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Chrome Manager — Intelligent lifecycle management.
SIGSTOP/SIGCONT for background, save tab list for restore."""

import json
import os
import subprocess
import sys

CHROME_BIN = "/opt/google/chrome/chrome"
TAB_FILE = os.path.expanduser("~/.deepseek/data/chrome_tabs.txt")


def chrome_status():
    """Check if Chrome is running and its RSS."""
    try:
        r = subprocess.run(
            "pgrep -a chrome | head -5", shell=True, capture_output=True, text=True
        )
        pids = r.stdout.strip()
        if not pids:
            return {"running": False, "pids": 0, "state": "dead"}

        r2 = subprocess.run(
            "ps -p $(pgrep -d',' chrome) -o rss= 2>/dev/null | awk '{s+=$1}END{print s}'",
            shell=True,
            capture_output=True,
            text=True,
        )
        rss_kb = int(r2.stdout.strip() or 0)

        # Check if stopped
        r3 = subprocess.run(
            "ps -p $(pgrep -d',' chrome) -o state= 2>/dev/null | head -1",
            shell=True,
            capture_output=True,
            text=True,
        )
        state = r3.stdout.strip()

        return {
            "running": True,
            "pids": len(pids.split("\\n")),
            "rss_mb": rss_kb // 1024,
            "state": "stopped" if "T" in state else "running",
        }
    except Exception:
        return {"running": False, "error": "check failed"}


def chrome_stop():
    """SIGSTOP Chrome — freeze in background, RAM stays allocated."""
    status = chrome_status()
    if not status["running"]:
        return {"action": "stop", "result": "already_dead"}
    subprocess.run("pkill -STOP chrome 2>/dev/null", shell=True)
    return {"action": "stop", "result": "stopped", "rss_mb": status["rss_mb"]}


def chrome_restore():
    """SIGCONT Chrome — resume from stopped state."""
    subprocess.run("pkill -CONT chrome 2>/dev/null", shell=True)
    return {"action": "restore", "result": "resumed"}


def chrome_kill(save_tabs=True):
    """Kill Chrome, optionally saving open tab URLs."""
    if save_tabs:
        try:
            # Extract URLs from Chrome's open tabs (via string dump)
            r = subprocess.run(
                "strings /proc/$(pgrep -o chrome)/mem 2>/dev/null | grep -E '^https?://' | sort -u | head -30",
                shell=True,
                capture_output=True,
                text=True,
                timeout=10,
            )
            with open(TAB_FILE, "w") as f:
                f.write(r.stdout)
        except Exception:
            pass

    subprocess.run("pkill chrome 2>/dev/null", shell=True)
    return {"action": "kill", "result": "killed", "tabs_saved": save_tabs}


def chrome_restore_session():
    """Restore Chrome with saved tabs."""
    if os.path.exists(TAB_FILE):
        subprocess.Popen(
            [CHROME_BIN, "--restore-last-session"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return {"action": "restore_session", "result": "launched"}
    return {"action": "restore_session", "result": "no_tabs_saved"}


def chrome_auto():
    """Auto-manage based on free RAM."""
    try:
        r = subprocess.run(
            "free -m|grep Mem|awk '{print $7}'",
            shell=True,
            capture_output=True,
            text=True,
        )
        ram_free = int(r.stdout.strip())
    except Exception:
        ram_free = 0

    status = chrome_status()

    if ram_free > 1500 and not status["running"]:
        chrome_restore_session()
        return {"decision": "restart", "ram_mb": ram_free}
    elif ram_free < 800 and status.get("state") == "running":
        chrome_stop()
        return {"decision": "stop", "ram_mb": ram_free}
    elif ram_free < 400 and status["running"]:
        chrome_kill()
        return {"decision": "kill", "ram_mb": ram_free}
    else:
        return {"decision": "keep", "ram_mb": ram_free, "chrome": status["state"]}


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "chrome_status",
                        "description": "Check Chrome running state + RSS",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "chrome_stop",
                        "description": "SIGSTOP Chrome (freeze, RAM keeps allocated)",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "chrome_restore",
                        "description": "SIGCONT Chrome (resume from stopped)",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "chrome_kill",
                        "description": "Kill Chrome + save tab list",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "chrome_auto",
                        "description": "Auto-manage based on free RAM",
                        "inputSchema": {"type": "object"},
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "chrome_status":
            r = chrome_status()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "chrome_stop":
            r = chrome_stop()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "chrome_restore":
            r = chrome_restore()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "chrome_kill":
            r = chrome_kill(a.get("save_tabs", True))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "chrome_auto":
            r = chrome_auto()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for l in sys.stdin:
        if not l.strip():
            continue
        try:
            req = json.loads(l)
            sys.stdout.write(json.dumps(handle(req)) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 0,
                        "error": {"code": -32000, "message": str(e)},
                    }
                )
                + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
