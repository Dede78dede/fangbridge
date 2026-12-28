"""
FangBridge Metrics — Real-time metrics collection and reporting.

Collects: system, memory, MCP health, gateway, timers.
Stores: data/metrics.jsonl (append-only log).
Exposes: /api/metrics (latest snapshot + trends).
"""

import json
import os
import subprocess
import time
from typing import Any

BASE = os.path.expanduser("~/.deepseek")
METRICS_FILE = os.path.join(BASE, "data", "metrics.jsonl")
SERVERS_DIR = os.path.join(BASE, "mcp-servers")

def _sh(cmd: str) -> str:
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5).stdout.strip()  # nosec B602
    except Exception:
        return "?"

def collect_system() -> dict[str, Any]:
    """Collect system metrics: RAM, disk, CPU, uptime."""
    ram = _sh("free -h | grep Mem | awk '{print $3\"/\"$2\" (\"$7\" free)\"}'")
    disk = _sh("df -h / | tail -1 | awk '{print $3\"/\"$2\" (\"$5\")\"}'")
    load = _sh("cat /proc/loadavg | awk '{print $1,$2,$3}'")
    uptime = _sh("uptime -p")
    return {
        "ram": ram or "?",
        "disk": disk or "?",
        "load": load or "?",
        "uptime": uptime or "?",
    }

def collect_memory() -> dict[str, Any]:
    """Collect FangBridge memory stats."""
    try:
        req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                         "params": {"name": "memory_stats", "arguments": {}}})
        r = subprocess.run(["python3", f"{SERVERS_DIR}/fangbridge_memory.py"],
                         input=req + "\n", capture_output=True, text=True, timeout=10,
                         env={**os.environ})
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
            except Exception:
                pass
    except Exception:
        pass
    return {"total": 0, "hippocampal": 0, "neocortical": 0, "hebbian": 0}

def collect_mcp_health() -> dict[str, Any]:
    """Quick MCP server health count."""
    health_file = os.path.join(BASE, "data", "mcp_health.json")
    if os.path.exists(health_file):
        try:
            with open(health_file) as f:
                data = json.load(f)
                return {
                    "total": data.get("total", 0),
                    "ok": data.get("ok", 0),
                    "fail": data.get("fail", 0),
                    "tools": data.get("total_tools", 0),
                }
        except Exception:
            pass

    # Fallback: quick count
    import glob
    count = len(glob.glob(f"{SERVERS_DIR}/fangbridge_*.py"))
    return {"total": count, "ok": count, "fail": 0, "tools": 0}

def collect_gateway() -> dict[str, Any]:
    """LLM Gateway metrics."""
    try:
        req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                         "params": {"name": "llm_gateway_status", "arguments": {}}})
        r = subprocess.run(["python3", f"{SERVERS_DIR}/llm_gateway.py"],
                         input=req + "\n", capture_output=True, text=True, timeout=10,
                         env={**os.environ})
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
            except Exception:
                pass
    except Exception:
        pass
    return {"online": False, "providers": {}}

def collect_openfang() -> dict[str, Any]:
    """OpenFang connectivity."""
    try:
        import urllib.request
        req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode()
        r = urllib.request.Request("http://127.0.0.1:50051/mcp", data=req,
                                    headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=3) as resp:  # nosec B310
            data = json.loads(resp.read())
            tools = data.get("result", {}).get("tools", [])
            return {"available": True, "tools": len(tools)}
    except Exception:
        return {"available": False, "tools": 0}

def collect_timers() -> dict[str, int]:
    """Active systemd timers count."""
    timers = ["fangbridge-sentinel", "fangbridge-health", "fangbridge-hands",
              "fangbridge-dashboard", "fangbridge-rule-learner",
              "fangbridge-jules-scheduler", "fangbridge-vacuum"]
    active = 0
    for t in timers:
        try:
            r = subprocess.run(["systemctl", "--user", "is-active", f"{t}.timer"],
                             capture_output=True, text=True, timeout=3)
            if r.stdout.strip() == "active":
                active += 1
        except Exception:
            pass
    return {"active": active, "total": len(timers)}

def collect_all() -> dict[str, Any]:
    """Collect all metrics into a single snapshot."""
    snapshot = {
        "ts": time.time(),
        "system": collect_system(),
        "memory": collect_memory(),
        "mcp": collect_mcp_health(),
        "gateway": collect_gateway(),
        "openfang": collect_openfang(),
        "timers": collect_timers(),
    }

    # Append to metrics log
    os.makedirs(os.path.dirname(METRICS_FILE), exist_ok=True)
    try:
        with open(METRICS_FILE, "a") as f:
            f.write(json.dumps(snapshot) + "\n")
    except Exception:
        pass

    return snapshot

def get_trends(limit: int = 20) -> dict[str, Any]:
    """Get recent trends from metrics log."""
    if not os.path.exists(METRICS_FILE):
        return {"entries": 0, "trend": "no data"}

    entries = []
    try:
        with open(METRICS_FILE) as f:
            for line in f:
                line = line.strip()
                if line:
                    entries.append(json.loads(line))
    except Exception:
        pass

    recent = entries[-limit:]

    if len(recent) < 2:
        return {"entries": len(recent), "trend": "insufficient data"}

    # Memory trend
    first_mem = recent[0].get("memory", {}).get("total", 0)
    last_mem = recent[-1].get("memory", {}).get("total", 0)
    mem_trend = "growing" if last_mem > first_mem else "stable" if last_mem == first_mem else "shrinking"

    # MCP health trend
    first_ok = recent[0].get("mcp", {}).get("ok", 0)
    last_ok = recent[-1].get("mcp", {}).get("ok", 0)

    return {
        "entries": len(recent),
        "memory_trend": mem_trend,
        "memory_delta": last_mem - first_mem,
        "mcp_health": f"{last_ok}/{recent[-1].get('mcp', {}).get('total', 0)}",
        "latest": recent[-1],
    }
