#!/usr/bin/env python3
"""
FangBridge MCP Logger — Intercetta e logga ogni chiamata MCP.
Si aggancia al pre-turn hook per tracciare l'uso dei server.
Scrive in ~/.deepseek/logs/mcp_calls.jsonl
"""
import json, os, time, subprocess

LOG_FILE = os.path.expanduser("~/.deepseek/logs/mcp_calls.jsonl")
os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

def log_call(server: str, method: str, tool: str = "", 
             success: bool = True, latency_ms: int = 0, 
             error: str = "", tokens: int = 0):
    """Log a single MCP call."""
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "server": server,
        "method": method,
        "tool": tool,
        "success": success,
        "latency_ms": latency_ms,
        "error": error[:200],
        "tokens": tokens,
    }
    with open(LOG_FILE, 'a') as f:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')

def log_health_check():
    """Log a quick health snapshot of all MCP servers."""
    # Servers that are background services, not stdio MCP — skip tools/list check
    _NON_MCP_SERVERS = {
        "fangbridge-self-healing", "fangbridge-sentinel", "fangbridge-background-launcher",
        "fangbridge-provider-health", "fangbridge-cache-warmer", "fangbridge-log-analyzer",
        "fangbridge-quota-optimizer", "fangbridge-mcp-diag", "fangbridge-capabilities",
        "fangbridge-mcp-logger", "fangbridge-decision",
    }
    
    mcp_path = os.path.expanduser("~/.deepseek/mcp.json")
    try:
        with open(mcp_path) as f:
            mcp = json.load(f)
    except:
        return {"error": "Cannot read mcp.json"}
    
    servers = mcp.get("servers", {})
    results = {}
    for name, cfg in servers.items():
        if name in _NON_MCP_SERVERS:
            continue  # Skip non-MCP background services
        args = cfg.get("args", [])
        if len(args) < 2: continue
        fpath = args[1]
        if not os.path.exists(fpath): continue
        
        t0 = time.time()
        try:
            r = subprocess.run(['python3', fpath],
                             input='{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n',
                             capture_output=True, text=True, timeout=5)
            latency = int((time.time() - t0) * 1000)
            ok = 'result' in r.stdout
            log_call(name, "tools/list", "", ok, latency, 
                    r.stderr[:200] if not ok else "")
            results[name] = {"ok": ok, "latency_ms": latency}
        except subprocess.TimeoutExpired:
            log_call(name, "tools/list", "", False, 5000, "timeout")
            results[name] = {"ok": False, "latency_ms": 5000, "error": "timeout"}
        except Exception as e:
            log_call(name, "tools/list", "", False, 0, str(e)[:200])
            results[name] = {"ok": False, "error": str(e)[:100]}
    
    return results

def get_daily_summary():
    """Return summary of today's MCP calls."""
    today = time.strftime("%Y-%m-%d")
    calls = []
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE) as f:
            for line in f:
                try:
                    c = json.loads(line)
                    if c.get("ts", "").startswith(today):
                        calls.append(c)
                except: pass
    
    ok = sum(1 for c in calls if c.get("success"))
    fail = sum(1 for c in calls if not c.get("success"))
    servers = {}
    for c in calls:
        s = c.get("server", "unknown")
        servers[s] = servers.get(s, {"ok": 0, "fail": 0, "total_latency": 0})
        if c.get("success"): servers[s]["ok"] += 1
        else: servers[s]["fail"] += 1
        servers[s]["total_latency"] += c.get("latency_ms", 0)
    
    # Compute avg latency
    for s in servers:
        total = servers[s]["ok"] + servers[s]["fail"]
        servers[s]["avg_latency_ms"] = servers[s]["total_latency"] // max(total, 1)
        del servers[s]["total_latency"]
    
    return {
        "date": today,
        "total_calls": len(calls),
        "ok": ok, "fail": fail,
        "servers": servers
    }

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--health":
        results = log_health_check()
        print(json.dumps(results, indent=2))
    elif len(sys.argv) > 1 and sys.argv[1] == "--summary":
        print(json.dumps(get_daily_summary(), indent=2))
    else:
        # Default: run health check
        results = log_health_check()
        print(f"Logged {len(results)} servers")
