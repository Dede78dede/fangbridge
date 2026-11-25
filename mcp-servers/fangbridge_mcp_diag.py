#!/usr/bin/env python3
"""
FangBridge MCP Diagnostics — Log every MCP/Hands/Engram call for debugging.
Runs inline: wrap any MCP server call to log request, response, errors, timing.
Usage: diag_log("server_name", request_json, response_json, latency_ms, error)
"""
import json, os, time, inspect

LOG_DIR = os.path.expanduser("~/.deepseek/logs/diag")
os.makedirs(LOG_DIR, exist_ok=True)

def diag_log(server: str, request: dict, response: dict = None, 
             latency_ms: int = 0, error: str = None):
    """Log a single MCP call."""
    entry = {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "server": server,
        "method": request.get("method", "?"),
        "tool": request.get("params", {}).get("name", "-"),
        "latency_ms": latency_ms,
        "ok": response is not None and "result" in response,
        "error": error[:200] if error else None,
    }
    
    # Write to daily log
    logfile = os.path.join(LOG_DIR, f"mcp_{time.strftime('%Y%m%d')}.jsonl")
    with open(logfile, 'a') as f:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')

def diag_summary():
    """Return summary of recent MCP activity."""
    logfile = os.path.join(LOG_DIR, f"mcp_{time.strftime('%Y%m%d')}.jsonl")
    if not os.path.exists(logfile):
        return {"status": "no_data", "calls": 0}
    
    calls = []
    with open(logfile) as f:
        for line in f:
            try: calls.append(json.loads(line))
            except: pass
    
    ok = sum(1 for c in calls if c.get("ok"))
    fail = sum(1 for c in calls if not c.get("ok"))
    servers = {}
    for c in calls:
        s = c["server"]
        servers[s] = servers.get(s, {"ok": 0, "fail": 0})
        if c.get("ok"): servers[s]["ok"] += 1
        else: servers[s]["fail"] += 1
    
    return {
        "status": "ok" if fail == 0 else "degraded",
        "calls": len(calls),
        "ok": ok, "fail": fail,
        "servers": {s: v for s, v in servers.items() if v["fail"] > 0},
        "last_call": calls[-1] if calls else None,
    }

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--summary":
        print(json.dumps(diag_summary(), indent=2))
    else:
        print(json.dumps(diag_summary(), indent=2))
