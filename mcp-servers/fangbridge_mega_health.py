#!/usr/bin/env python3
"""FangBridge Mega Health — unified dashboard across all systems."""

import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
BASE = os.path.expanduser("~/.deepseek/mcp-servers")
OPENFANG_URL = "http://127.0.0.1:50051/mcp"


def check_fangbridge() -> dict:
    """Check FangBridge health via diag tool."""
    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "fangbridge_diag", "arguments": {}},
            }
        )
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_diag.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=15,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    data = json.loads(resp["result"]["content"][0]["text"])
                    return {
                        "status": "online",
                        "ram": data.get("system", {}).get("ram", "?"),
                        "network": data.get("network", {}).get("connectivity", "?"),
                    }
            except Exception:
                pass
        return {"status": "degraded"}
    except Exception:
        return {"status": "offline"}


def check_openfang() -> dict:
    """Check OpenFang health."""
    try:
        req_body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        data = json.dumps(req_body).encode()
        request = urllib.request.Request(
            OPENFANG_URL, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=5) as r:
            resp = json.loads(r.read())
            tools = len(resp.get("result", {}).get("tools", []))
            return {"status": "online", "tools": tools}
    except Exception:
        return {"status": "offline"}


def check_engram() -> dict:
    """Check Engram memory."""
    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "engram_search", "arguments": {"query": "health"}},
            }
        )
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_engram_bridge.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=10,
        )
        if "result" in r.stdout:
            return {"status": "online"}
        return {"status": "degraded"}
    except Exception:
        return {"status": "offline"}


def check_claw() -> dict:
    """Check Claw subsystems."""
    results = {}
    for name, script in [
        ("picoclaw", "picoclaw_agent.py"),
        ("dbus", "claw_dbus.py"),
        ("ssh", "claw_ssh.py"),
        ("zeroclaw", "zeroclaw_gateway.py"),
    ]:
        try:
            r = subprocess.run(
                [
                    "python3",
                    "-c",
                    f"compile(open('{BASE}/{script}').read(),'x','exec')",
                ],
                capture_output=True,
                text=True,
                timeout=3,
            )
            results[name] = "ok" if r.returncode == 0 else "syntax_error"
        except Exception:
            results[name] = "not_found"
    return results


def mega_health() -> dict:
    """Aggregate health from all systems."""
    return {
        "ts": time.time(),
        "fangbridge": check_fangbridge(),
        "openfang": check_openfang(),
        "engram": check_engram(),
        "claw": check_claw(),
        "system": {
            "ram": subprocess.run(
                "free -h | grep Mem | awk '{print $3\"/\"$2}'",
                shell=True,
                capture_output=True,
                text=True,
            ).stdout.strip(),
            "uptime": subprocess.run(
                "uptime -p", shell=True, capture_output=True, text=True
            ).stdout.strip(),
        },
    }


def handle(req: dict) -> dict:
    method = req.get("method", "")
    rid = req.get("id", 1)

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "mega_health",
                        "description": "Unified health dashboard: FangBridge + OpenFang + Engram + Claw + System. One call, all systems.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }

    if method == "tools/call":
        name = req.get("params", {}).get("name", "")
        if name == "mega_health":
            result = mega_health()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
            }

    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
