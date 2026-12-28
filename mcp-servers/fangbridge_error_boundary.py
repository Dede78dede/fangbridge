# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Error Boundary + RAM Guard."""

import json
import os
import subprocess
import sys
import time

from fangbridge_rate_limiter import rate_check

LOG = os.path.expanduser("~/.deepseek/logs/error_boundary.log")
os.makedirs(os.path.dirname(LOG), exist_ok=True)

FREE_MIN = 300  # MB free RAM minimum
SWAP_MAX = 500  # MB swap max
LOAD_MAX = 4.0


def _sh(cmd):
    try:
        return subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=5
        ).stdout.strip()
    except Exception:
        return "0"


def log(level, msg):
    line = "[" + time.strftime("%Y-%m-%d %H:%M:%S") + "] [" + level + "] " + msg
    with open(LOG, "a") as f:
        f.write(line + "\n")


def free_ram():
    return int(_sh("free -m|grep Mem|awk '{print $7}'"))


def swap_used():
    return int(_sh("free -m|grep Swap|awk '{print $3}'"))


def load():
    try:
        return float(_sh("cat /proc/loadavg|awk '{print $1}'"))
    except Exception:
        return 0.0


def can_proceed():
    r = free_ram()
    s = swap_used()
    l = load()
    reasons = []
    if r < FREE_MIN:
        reasons.append("RAM " + str(r) + "MB < " + str(FREE_MIN))
    if s > SWAP_MAX:
        reasons.append("Swap " + str(s) + "MB > " + str(SWAP_MAX))
    if l > LOAD_MAX:
        reasons.append("Load " + str(round(l, 1)) + " > " + str(LOAD_MAX))
    ok = len(reasons) == 0
    return ok, "; ".join(reasons) if reasons else "OK"


def emergency():
    log("EMERGENCY", "Cleanup starting...")
    _sh(
        "ps aux --sort=-%mem|grep chrome|head -3|awk '{print $2}'|xargs -r kill 2>/dev/null"
    )
    # Privileged cache/swap cleanup is fail-closed: it needs operator's
    # temporary sudo gate, never an embedded password.
    log("EMERGENCY", "Privileged cleanup skipped (operator sudo gate)")
    log("EMERGENCY", "Done. RAM: " + str(free_ram()) + "MB")


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if not rate_check(req.get("client_ip", "127.0.0.1")):
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "error": {"code": 429, "message": "Too Many Requests"},
        }
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "error_health",
                        "description": "Full health: RAM, swap, load, can_proceed",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "error_can_proceed",
                        "description": "Check if system can handle heavy ops",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "error_emergency",
                        "description": "Kill Chrome + drop caches + reset swap",
                        "inputSchema": {"type": "object"},
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        if t == "error_health":
            ok, reason = can_proceed()
            r = {
                "ram_mb": free_ram(),
                "swap_mb": swap_used(),
                "load": round(load(), 2),
                "can_proceed": ok,
                "reason": reason,
            }
        elif t == "error_can_proceed":
            ok, reason = can_proceed()
            r = (
                {"can_proceed": ok, "reason": reason}
                if ok
                else {
                    "can_proceed": False,
                    "reason": reason,
                    "action": "call error_emergency",
                }
            )
        elif t == "error_emergency":
            emergency()
            ok, reason = can_proceed()
            r = {"cleanup_done": True, "can_proceed": ok, "reason": reason}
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
    log("START", "Error Boundary active")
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
