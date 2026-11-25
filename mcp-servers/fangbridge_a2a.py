# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge A2A Protocol — Agent-to-Agent direct MCP communication.
Enables MCP servers to call each other without going through the TUI.
Inspired by Jarvis A2AProtocol + Inter-Instance Resonance Layer."""
import json, sys, os, subprocess, threading, time, sqlite3

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
DB = os.path.expanduser("~/.deepseek/data/a2a.db")
os.makedirs(os.path.dirname(DB), exist_ok=True)

conn = sqlite3.connect(DB, check_same_thread=False)
conn.execute("CREATE TABLE IF NOT EXISTS a2a_log(ts REAL, from_server TEXT, to_server TEXT, tool TEXT, ok INTEGER, elapsed_ms REAL)")
conn.execute("CREATE TABLE IF NOT EXISTS a2a_routes(from_server TEXT, to_server TEXT, tool TEXT, priority INTEGER DEFAULT 5)")
conn.commit()

def log(msg): print(f"[a2a] {msg}", file=sys.stderr)

def call_mcp(server_name, tool_name, arguments=None, timeout=15):
    """Call another MCP server directly. Returns (ok, result_dict)."""
    if arguments is None:
        arguments = {}
    
    server_file = f"{BASE}/{server_name}.py"
    if not os.path.exists(server_file):
        for alt in [f"{BASE}/fangbridge_{server_name}.py"]:
            if os.path.exists(alt):
                server_file = alt
                break
    
    if not os.path.exists(server_file):
        return False, {"error": f"Server {server_name} not found"}
    
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                      "params":{"name":tool_name,"arguments":arguments}})
    
    start = time.time()
    try:
        r = subprocess.run(["python3", server_file], input=req+"\n", 
                          capture_output=True, text=True, timeout=timeout)
        elapsed = round((time.time()-start)*1000)
        
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    conn.execute("INSERT INTO a2a_log VALUES(?,?,?,?,?,?)",
                               (time.time(), os.path.basename(__file__), server_name, tool_name, 1, elapsed))
                    conn.commit()
                    return True, json.loads(resp["result"]["content"][0]["text"])
            except: pass
        
        conn.execute("INSERT INTO a2a_log VALUES(?,?,?,?,?,?)",
                   (time.time(), os.path.basename(__file__), server_name, tool_name, 0, elapsed))
        conn.commit()
        return False, {"error": "No response", "stderr": r.stderr[:200]}
    except Exception as e:
        return False, {"error": str(e)}

# Pre-defined cross-server routes (what calls what)
ROUTES = {
    "orchestrator→memory": ("fangbridge_memory", "memory_store"),
    "orchestrator→sentinel": ("fangbridge_sentinel", "sentinel_scan"),
    "hands→memory": ("fangbridge_memory", "memory_persist"),
    "code_agent→sandbox": ("fangbridge_sandbox", "sandbox_execute"),
    "code_agent→security": ("fangbridge_security_scan", "security_audit"),
    "writer→code_quality": ("fangbridge_code_quality", "quality_score"),
    "predictive→sentinel": ("fangbridge_sentinel", "sentinel_autorestore"),
}

def execute_route(route_name, args=None):
    """Execute a pre-defined cross-server route."""
    if route_name not in ROUTES:
        return {"error": f"Unknown route: {route_name}", "available": list(ROUTES.keys())}
    server, tool = ROUTES[route_name]
    ok, result = call_mcp(server, tool, args or {})
    return {"route": route_name, "ok": ok, "result": result}

def chain_call(chain):
    """Execute a chain of A2A calls: output of one → input of next."""
    results = []
    context = {}
    for step in chain:
        server = step.get("server","")
        tool = step.get("tool","")
        args = step.get("args", {})
        # Inject context from previous step
        if context:
            args["_context"] = json.dumps(context)
        ok, result = call_mcp(server, tool, args)
        results.append({"server": server, "tool": tool, "ok": ok})
        if ok:
            context.update(result)
    return {"chain_results": results, "final_context": context}

def a2a_stats():
    """Return A2A communication statistics."""
    rows = conn.execute("SELECT to_server, COUNT(*), SUM(ok) FROM a2a_log GROUP BY to_server").fetchall()
    return [{"server": r[0], "calls": r[1], "success": r[2]} for r in rows]

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"a2a_call","description":"Call another MCP server directly","inputSchema":{"type":"object","properties":{"server":{"type":"string"},"tool":{"type":"string"},"args":{"type":"object"}},"required":["server","tool"]}},
            {"name":"a2a_route","description":"Execute pre-defined cross-server route","inputSchema":{"type":"object","properties":{"route":{"type":"string"}},"required":["route"]}},
            {"name":"a2a_chain","description":"Chain multiple A2A calls (output→input)","inputSchema":{"type":"object","properties":{"chain":{"type":"array"}},"required":["chain"]}},
            {"name":"a2a_stats","description":"A2A communication statistics","inputSchema":{"type":"object"}},
            {"name":"a2a_routes","description":"List available cross-server routes","inputSchema":{"type":"object"}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name",""); a = p.get("arguments",{})
        if t == "a2a_call":
            ok, result = call_mcp(a["server"], a["tool"], a.get("args",{}))
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"ok":ok,"result":result})}]}}
        elif t == "a2a_route":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(execute_route(a["route"]))}]}}
        elif t == "a2a_chain":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(chain_call(a["chain"]))}]}}
        elif t == "a2a_stats":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(a2a_stats())}]}}
        elif t == "a2a_routes":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(list(ROUTES.keys()))}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    log("A2A Protocol active — 7 pre-defined routes, 5 tools")
    for l in sys.stdin:
        if not l.strip(): continue
        try: req=json.loads(l); sys.stdout.write(json.dumps(handle(req))+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
