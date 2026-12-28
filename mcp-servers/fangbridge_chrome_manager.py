# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Chrome Manager — lifecycle via /proc and signals.

Batch A hardening (Fase252): no shell, no pkill by name pattern, no
scraping of Chrome process memory for tab URLs (privacy + injection
surface). Only processes owned by the current uid whose comm is
exactly chrome/chromium are signalled, by pid.
"""

import json
import os
import signal
import subprocess
import sys

CHROME_BIN = "/opt/google/chrome/chrome"
TAB_FILE = os.path.expanduser("~/.deepseek/data/chrome_tabs.txt")
_CHROME_COMMS = {"chrome", "chromium"}


def _chrome_processes():
    """Return [{pid, rss_kb, state}] for own-uid Chrome processes."""
    uid = os.getuid()
    page_kb = os.sysconf("SC_PAGE_SIZE") // 1024
    found = []
    try:
        entries = os.listdir("/proc")
    except OSError:
        return found
    for entry in entries:
        if not entry.isdigit():
            continue
        base = f"/proc/{entry}"
        try:
            with open(f"{base}/status", encoding="utf-8") as fh:
                status = fh.read()
            proc_uid = None
            comm = ""
            for line in status.splitlines():
                if line.startswith("Uid:"):
                    proc_uid = int(line.split()[1])
                elif line.startswith("Name:"):
                    comm = line.split(None, 1)[1].strip()
            if proc_uid != uid or comm not in _CHROME_COMMS:
                continue
            with open(f"{base}/stat", encoding="utf-8") as fh:
                stat = fh.read()
            state = stat.rsplit(")", 1)[1].split()[0]
            with open(f"{base}/statm", encoding="utf-8") as fh:
                rss_pages = int(fh.read().split()[1])
        except (OSError, ValueError, IndexError):
            continue
        found.append({"pid": int(entry), "rss_kb": rss_pages * page_kb,
                      "state": state})
    return sorted(found, key=lambda p: p["pid"])


def _signal_chrome(sig):
    """Send sig to own Chrome pids; return how many were signalled."""
    sent = 0
    for proc in _chrome_processes():
        try:
            os.kill(proc["pid"], sig)
            sent += 1
        except (ProcessLookupError, PermissionError):
            continue
    return sent


def chrome_status():
    """Check if Chrome is running and its RSS."""
    procs = _chrome_processes()
    if not procs:
        return {"running": False, "pids": 0, "state": "dead"}
    return {
        "running": True,
        "pids": len(procs),
        "rss_mb": sum(p["rss_kb"] for p in procs) // 1024,
        "state": "stopped" if any(p["state"] == "T" for p in procs)
                 else "running",
    }


def chrome_stop():
    """SIGSTOP Chrome — freeze in background, RAM stays allocated."""
    status = chrome_status()
    if not status["running"]:
        return {"action": "stop", "result": "already_dead"}
    sent = _signal_chrome(signal.SIGSTOP)
    return {"action": "stop", "result": "stopped" if sent else "failed",
            "signalled": sent, "rss_mb": status["rss_mb"]}


def chrome_restore():
    """SIGCONT Chrome — resume from stopped state."""
    sent = _signal_chrome(signal.SIGCONT)
    return {"action": "restore",
            "result": "resumed" if sent else "not_running",
            "signalled": sent}


def chrome_kill(save_tabs=True):
    """Kill Chrome (SIGTERM to own pids).

    Tab URLs are no longer scraped from process memory: Chrome's own
    --restore-last-session is the restore path, so save_tabs is kept
    only for schema compatibility and reports tabs_saved=False.
    """
    sent = _signal_chrome(signal.SIGTERM)
    return {"action": "kill",
            "result": "killed" if sent else "not_running",
            "signalled": sent, "tabs_saved": False,
            "tabs_note": "memory scrape removed; use restore-last-session"}


def chrome_restore_session():
    """Restore Chrome with its own last-session restore."""
    if not (os.path.isfile(CHROME_BIN) and os.access(CHROME_BIN, os.X_OK)):
        return {"action": "restore_session", "result": "chrome_bin_missing"}
    subprocess.Popen(
        [CHROME_BIN, "--restore-last-session"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True, close_fds=True,
    )
    return {"action": "restore_session", "result": "launched"}


def _mem_available_mb():
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    return 0


def chrome_auto():
    """Auto-manage based on available RAM (kill < stop < restart)."""
    ram_free = _mem_available_mb()
    status = chrome_status()
    if ram_free < 400 and status["running"]:
        chrome_kill()
        return {"decision": "kill", "ram_mb": ram_free}
    if ram_free < 800 and status.get("state") == "running":
        chrome_stop()
        return {"decision": "stop", "ram_mb": ram_free}
    if ram_free > 1500 and not status["running"]:
        chrome_restore_session()
        return {"decision": "restart", "ram_mb": ram_free}
    return {"decision": "keep", "ram_mb": ram_free,
            "chrome": status["state"]}


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {"name": "chrome_status",
                     "description": "Check Chrome running state + RSS",
                     "inputSchema": {"type": "object"}},
                    {"name": "chrome_stop",
                     "description": "SIGSTOP Chrome (freeze, RAM keeps allocated)",
                     "inputSchema": {"type": "object"}},
                    {"name": "chrome_restore",
                     "description": "SIGCONT Chrome (resume from stopped)",
                     "inputSchema": {"type": "object"}},
                    {"name": "chrome_kill",
                     "description": "SIGTERM own Chrome pids",
                     "inputSchema": {"type": "object"}},
                    {"name": "chrome_auto",
                     "description": "Auto-manage based on available RAM",
                     "inputSchema": {"type": "object"}},
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if not isinstance(a, dict):
            a = {}
        if t == "chrome_status":
            r = chrome_status()
        elif t == "chrome_stop":
            r = chrome_stop()
        elif t == "chrome_restore":
            r = chrome_restore()
        elif t == "chrome_kill":
            r = chrome_kill(a.get("save_tabs", True))
        elif t == "chrome_auto":
            r = chrome_auto()
        else:
            return {"jsonrpc": "2.0", "id": rid,
                    "error": {"code": -32601, "message": "Not found"}}
        return {"jsonrpc": "2.0", "id": rid,
                "result": {"content": [
                    {"type": "text", "text": json.dumps(r)}]}}
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": "Not found"}}


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            sys.stdout.write(json.dumps(handle(req)) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(json.dumps(
                {"jsonrpc": "2.0", "id": 0,
                 "error": {"code": -32000, "message": str(e)}}) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
