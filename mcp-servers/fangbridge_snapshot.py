# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Snapshot MCP — System state snapshots."""

import json
import os
import subprocess
import time

DIR = os.path.expanduser("~/.deepseek/data/snapshots")
os.makedirs(DIR, exist_ok=True)


def _run(cmd):
    try:
        return subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=10
        ).stdout.strip()
    except Exception:
        return "(error)"


def take():
    ts = time.strftime("%Y-%m-%dT%H:%M:%S")
    s = {
        "timestamp": ts,
        "ram": _run("free -h|grep Mem|awk '{print $3\"/\"$2}'"),
        "disk": _run("df -h /|tail -1|awk '{print $5}'"),
        "load": _run("uptime|awk -F'load average:' '{print $2}'"),
        "procs": _run("ps aux|wc -l"),
        "network": _run(
            "ping -c1 -W1 1.1.1.1>/dev/null 2>&1 && echo ONLINE||echo OFFLINE"
        ),
        "swap": _run("swapon --show 2>/dev/null|tail -1|awk '{print $3\"/\"$4}'"),
        "temp": _run("sensors 2>/dev/null|grep Package|head -1|awk '{print $2}'"),
        "services": _run(
            "systemctl --user is-active fangbridge-gateway fangbridge-memory 2>/dev/null|tr '\n' ' '"
        ),
        "journal": _run("journalctl --disk-usage 2>/dev/null"),
        "uptime": _run("uptime -p"),
    }
    fn = f"{DIR}/snapshot-{ts.replace(':', '-')}.json"
    with open(fn, "w") as f:
        json.dump(s, f)
    files = sorted(os.listdir(DIR))
    for old in files[:-168]:
        os.remove(f"{DIR}/{old}")
    return {"saved": ts, "file": fn, "metrics": s}


def list_snap(limit=10):
    files = sorted(os.listdir(DIR), reverse=True)[:limit]
    return [
        json.load(open(f"{DIR}/{f}")) for f in files if os.path.exists(f"{DIR}/{f}")
    ]

TOOLS = [
    ("snapshot_take", "Take system snapshot", None),
    ("snapshot_list", "List recent snapshots", None),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    if name == "snapshot_take":
        return take()
    # Fase36: prima leggeva limit da params invece che da arguments (bug).
    return list_snap(args.get("limit", 10))


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-snapshot", "1.0", handler, TOOLS, timeout=60)
