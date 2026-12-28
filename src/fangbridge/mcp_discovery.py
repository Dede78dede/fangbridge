"""
FangBridge MCP Discovery — Scan, health-check, and register all MCP servers.

Reads mcp.json, calls tools/list on each server, records results.
Run: python3 -m fangbridge.mcp_discovery [--json]

Output: data/mcp_health.json (updated on each run)
"""

import glob
import json
import os
from typing import Any
import subprocess
import sys
import time

BASE = os.path.expanduser("~/.deepseek")
MCP_JSON = os.path.join(BASE, "mcp.json")
HEALTH_FILE = os.path.join(BASE, "data", "mcp_health.json")
SERVERS_DIR = os.path.join(BASE, "mcp-servers")

def discover_servers() -> list[str]:
    """Find all FangBridge MCP server files."""
    servers = []
    for f in sorted(glob.glob(os.path.join(SERVERS_DIR, "fangbridge_*.py"))):
        servers.append(os.path.basename(f))
    # Add extra servers
    for extra in ["llm_gateway.py"]:
        if os.path.exists(os.path.join(SERVERS_DIR, extra)):
            servers.append(extra)
    return servers

def check_server(server: str, timeout: int = 8) -> dict[str, Any]:
    """Check if an MCP server responds to tools/list."""
    path = os.path.join(SERVERS_DIR, server)
    if not os.path.exists(path):
        return {"server": server, "status": "missing", "tools": 0, "error": "file not found"}

    req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})

    try:
        t0 = time.time()
        r = subprocess.run(
            ["python3", path],
            input=req + "\n",
            capture_output=True, text=True,
            timeout=timeout,
            env={**os.environ}
        )
        elapsed = time.time() - t0

        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp and "tools" in resp["result"]:
                    tools = resp["result"]["tools"]
                    return {
                        "server": server,
                        "status": "ok",
                        "tools": len(tools),
                        "tool_names": [t["name"] for t in tools[:5]],
                        "elapsed_ms": int(elapsed * 1000),
                        "error": None
                    }
                elif "error" in resp:
                    return {
                        "server": server,
                        "status": "error",
                        "tools": 0,
                        "elapsed_ms": int(elapsed * 1000),
                        "error": resp["error"].get("message", "unknown")[:100]
                    }
            except Exception:
                pass

        # No valid JSON-RPC response
        return {
            "server": server,
            "status": "no_response",
            "tools": 0,
            "elapsed_ms": int(elapsed * 1000),
            "error": r.stderr[:100] if r.stderr else "no valid JSON-RPC output"
        }

    except subprocess.TimeoutExpired:
        return {"server": server, "status": "timeout", "tools": 0, "elapsed_ms": timeout * 1000, "error": f"timeout after {timeout}s"}
    except Exception as e:
        return {"server": server, "status": "crash", "tools": 0, "elapsed_ms": 0, "error": str(e)[:100]}

def run_discovery(servers: list[str] | None = None, timeout: int = 8) -> dict[str, Any]:
    """Run full discovery on all or specified servers."""
    if servers is None:
        servers = discover_servers()

    results = []
    ok = 0
    fail = 0
    total_tools = 0

    t0 = time.time()

    for server in servers:
        result = check_server(server, timeout)
        results.append(result)
        if result["status"] == "ok":
            ok += 1
            total_tools += result["tools"]
        else:
            fail += 1

    elapsed = time.time() - t0

    report = {
        "ts": time.time(),
        "total": len(servers),
        "ok": ok,
        "fail": fail,
        "total_tools": total_tools,
        "elapsed_s": round(elapsed, 2),
        "servers": results,
    }

    # Save to file
    os.makedirs(os.path.dirname(HEALTH_FILE), exist_ok=True)
    with open(HEALTH_FILE, "w") as f:
        json.dump(report, f, indent=2)

    return report

def print_report(report: dict[str, Any]) -> None:
    """Print a human-readable report."""
    print(f"\n{'='*60}")
    print(f" FangBridge MCP Discovery — {report['ok']}/{report['total']} healthy")
    print(f" Total tools: {report['total_tools']} across {report['ok']} servers")
    print(f" Elapsed: {report['elapsed_s']}s")
    print(f"{'='*60}\n")

    for s in report["servers"]:
        if s["status"] == "ok":
            tools_str = ", ".join(s["tool_names"][:3])
            print(f"  ✅ {s['server']:<40} {s['tools']:>2} tools  ({s['elapsed_ms']}ms)")
        elif s["status"] == "timeout":
            print(f"  ⏱️  {s['server']:<40} TIMEOUT")
        elif s["status"] == "no_response":
            print(f"  ⚠️  {s['server']:<40} NO RESPONSE (service?)")
        else:
            print(f"  ❌ {s['server']:<40} {s['status']}: {s.get('error','?')[:50]}")

if __name__ == "__main__":
    servers = None
    if len(sys.argv) > 1 and sys.argv[1] not in ("--json",):
        servers = sys.argv[1:]

    report = run_discovery(servers)

    if "--json" in sys.argv:
        print(json.dumps(report, indent=2))
    else:
        print_report(report)
