#!/usr/bin/env python3
"""FangBridge Compose Pattern — execute N patterns in pipeline."""
import json, sys, os, time, subprocess
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
BASE = os.path.expanduser("~/.deepseek/mcp-servers")

PATTERN_SERVERS = {
    "sequential": "fangbridge_sequential.py",
    "roma": "fangbridge_roma.py",
    "mixture": "fangbridge_mixture.py",
    "distillation": "fangbridge_distillation.py",
    "debate": "fangbridge_debate.py",
}

def run_pattern(pattern_name: str, query: str) -> dict:
    """Run a single pattern via its MCP server."""
    server_file = PATTERN_SERVERS.get(pattern_name)
    if not server_file:
        return {"error": f"Unknown pattern: {pattern_name}"}
    
    try:
        tool_name = f"{pattern_name}_run" if pattern_name != "debate" else "debate_run"
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                         "params":{"name":tool_name,"arguments":{"query":query}}})
        r = subprocess.run(["python3", f"{BASE}/{server_file}"],
                          input=req+"\n", capture_output=True, text=True, timeout=60)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
            except: pass
        return {"error": "no response"}
    except Exception as e:
        return {"error": str(e)}

def compose_patterns(patterns: list[str], query: str) -> dict:
    """Execute patterns in pipeline: output of pattern N → input of pattern N+1."""
    results = []
    current_query = query
    
    for i, pattern in enumerate(patterns):
        start = time.time()
        result = run_pattern(pattern, current_query)
        elapsed = int((time.time() - start) * 1000)
        
        step = {"step": i+1, "pattern": pattern, "elapsed_ms": elapsed, "result": result}
        results.append(step)
        
        # Extract output text for next pattern's input
        if isinstance(result, dict):
            current_query = result.get("result", result.get("verdict", json.dumps(result)))[:500]
    
    return {
        "pipeline": patterns,
        "steps": results,
        "total_patterns": len(patterns),
        "final_output": current_query[:1000],
    }

def handle(req: dict) -> dict:
    method = req.get("method","")
    params = req.get("params",{})
    rid = req.get("id",1)
    
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"compose_patterns","description":"Execute multiple FangBridge patterns in pipeline. Each pattern's output becomes the next pattern's input. Example: ['roma','sequential','debate']",
             "inputSchema":{"type":"object","properties":{
                 "patterns":{"type":"array","items":{"type":"string"}},
                 "query":{"type":"string"}
             },"required":["patterns","query"]}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name","")
        args = params.get("arguments",{})
        if name == "compose_patterns":
            result = compose_patterns(args["patterns"], args["query"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
    
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
