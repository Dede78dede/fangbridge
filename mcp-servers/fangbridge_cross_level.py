# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Cross-Level Integration — Orchestrator↔Hands↔Memory↔Engram bridge.
Autonomous pipeline: detect event → route to handler → store result → sync engram."""
import json
import os
import subprocess
import sys
import time

BASE = os.path.expanduser("~/.deepseek/mcp-servers")

def log(msg): print(f"[cross] {msg}", file=sys.stderr)

# Cross-level pipelines
PIPELINES = {
    "security_event": [
        {"server": "fangbridge_security_scan", "tool": "security_audit", "desc": "Scan for vulnerabilities"},
        {"server": "fangbridge_sentinel", "tool": "sentinel_scan", "desc": "Deep system scan"},
        {"server": "fangbridge_memory", "tool": "memory_store", "desc": "Store findings in memory"},
    ],
    "code_change": [
        {"server": "fangbridge_code_agent", "tool": "code_hotspot", "desc": "Analyze changed file"},
        {"server": "fangbridge_code_quality", "tool": "quality_score", "desc": "Score maintainability"},
        {"server": "fangbridge_memory", "tool": "memory_store", "desc": "Store analysis"},
    ],
    "system_health": [
        {"server": "fangbridge_error_boundary", "tool": "error_health", "desc": "Check RAM/Swap/Load"},
        {"server": "fangbridge_predictive", "tool": "predictive_scan", "desc": "Predictive analysis"},
        {"server": "fangbridge_orchestrator_manager", "tool": "orch_health", "desc": "Pool status"},
    ],
    "memory_consolidation": [
        {"server": "fangbridge_memory", "tool": "memory_persist", "desc": "Flush cache to DB"},
        {"server": "fangbridge_memory", "tool": "memory_stats", "desc": "Get stats"},
        {"server": "fangbridge_engram_bridge", "tool": "engram_sync", "desc": "Sync to Engram"},
    ],
}

def call_server(server, tool, args=None):
    """Call a server via subprocess. Returns result dict or None."""
    server_file = os.path.join(BASE, server + ".py")
    if not os.path.exists(server_file):
        return {"error": f"Server file not found: {server}"}

    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                      "params":{"name":tool,"arguments":args or {}}})
    try:
        r = subprocess.run(["python3", server_file], input=req+"\n",
                          capture_output=True, text=True, timeout=20)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
            except: pass
        return {"error": "No response", "stderr": r.stderr[:200]}
    except Exception as e:
        return {"error": str(e)}

def execute_pipeline(name, context=None):
    """Execute a named cross-level pipeline."""
    if name not in PIPELINES:
        return {"error": f"Unknown pipeline: {name}", "available": list(PIPELINES.keys())}

    results = []
    ctx = context or {}
    for step in PIPELINES[name]:
        start = time.time()
        result = call_server(step["server"], step["tool"], ctx)
        elapsed = round((time.time()-start)*1000)
        ok = "error" not in str(result).lower()[:50] if result else False
        results.append({
            "step": step["desc"],
            "server": step["server"],
            "tool": step["tool"],
            "ok": ok,
            "elapsed_ms": elapsed,
            "result": result
        })
        if ok and isinstance(result, dict):
            ctx.update(result)

    return {"pipeline": name, "steps": len(results), "results": results}

def health_pulse():
    """Single-command full health pulse across all layers."""
    pipeline_result = execute_pipeline("system_health")

    # Count active servers
    active = sum(1 for f in os.listdir(BASE) if f.startswith("fangbridge_") and f.endswith(".py"))

    return {
        "active_servers": active,
        "pipelines": list(PIPELINES.keys()),
        "health": pipeline_result
    }

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"cross_pipeline","description":"Execute named cross-level pipeline","inputSchema":{"type":"object","properties":{"name":{"type":"string"},"context":{"type":"object"}},"required":["name"]}},
            {"name":"cross_pulse","description":"Full health pulse across all layers","inputSchema":{"type":"object"}},
            {"name":"cross_pipelines","description":"List available pipelines","inputSchema":{"type":"object"}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name",""); a = p.get("arguments",{})
        if t == "cross_pipeline":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(execute_pipeline(a["name"], a.get("context",{})))}]}}
        elif t == "cross_pulse":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(health_pulse())}]}}
        elif t == "cross_pipelines":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(list(PIPELINES.keys()))}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    log(f"Cross-Level Integration active — {len(PIPELINES)} pipelines, 3 tools")
    for l in sys.stdin:
        if not l.strip(): continue
        try: req=json.loads(l); sys.stdout.write(json.dumps(handle(req))+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
