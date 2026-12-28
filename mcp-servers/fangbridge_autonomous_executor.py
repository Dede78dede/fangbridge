#!/usr/bin/env python3
"""
FangBridge Autonomous Executor — Background tentacle runner.
Reads metacontroller_plan.json and executes tentacles in parallel.
Bridges the gap between planning and doing.

Runs after post-turn hook. Results saved for next turn's LLM.
"""
import json
import os
import subprocess
import threading
import time

PLAN_FILE = os.path.expanduser("~/.deepseek/data/metacontroller_plan.json")
RESULTS_FILE = os.path.expanduser("~/.deepseek/data/autonomous_results.json")
MCP_DIR = os.path.expanduser("~/.deepseek/mcp-servers")

# Mapping: tentacle name → (mcp_server, tool_name, args)
TENTACLE_EXECUTORS = {
    "epistemic_check":    (None, None, None),  # Inline Python, no MCP call needed
    "tokenflux_compress": ("fangbridge_tokenflux.py", "tokenflux_compress", {}),
    "memory_search":      ("fangbridge_memory.py", "memory_search", {"query": "recent context"}),
    "planner_plan":       ("fangbridge_planner.py", "planner_plan", {}),
    "autonomy_check":     ("fangbridge_autonomy.py", "autonomy_check", {}),
    "predictive_scan":    ("fangbridge_predictive.py", "predictive_scan", {}),
    "sentinel_scan":      ("fangbridge_sentinel.py", "sentinel_scan", {}),
    "debate_run":         ("fangbridge_debate.py", "debate_run", {}),
    "distill_run":        ("fangbridge_distillation.py", "distill_run", {}),
    "autonomy_plan":      ("fangbridge_autonomy.py", "autonomy_plan", {}),
    "codebase_map_generate": ("fangbridge_codebase_map.py", "codebase_map_generate", {}),
}

def run_tentacle(name: str, tool: str, args: dict, timeout: int = 30) -> dict:
    """Execute a single tentacle via its MCP server."""
    server_file = os.path.join(MCP_DIR, TENTACLE_EXECUTORS[name][0]) if name in TENTACLE_EXECUTORS else None
    if not server_file or not os.path.exists(server_file):
        return {"name": name, "status": "skipped", "reason": "no executor"}

    req = {
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": tool, "arguments": args}
    }

    try:
        r = subprocess.run(
            ["python3", server_file],
            input=json.dumps(req) + "\n",
            capture_output=True, text=True, timeout=timeout
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return {"name": name, "status": "ok", "data": json.loads(resp["result"]["content"][0]["text"])}
            except (json.JSONDecodeError, KeyError, IndexError, TypeError):
                continue
        return {"name": name, "status": "error", "reason": r.stderr[:100] or "no output"}
    except subprocess.TimeoutExpired:
        return {"name": name, "status": "timeout"}
    except Exception as e:
        return {"name": name, "status": "error", "reason": str(e)[:100]}

def run_epistemic_check(message: str) -> dict:
    """Inline epistemic check — no MCP server needed."""
    impossible = [
        ("will X happen", "Cannot predict future"),
        ("when will", "Cannot predict specific dates"),
        ("meaning of life", "Philosophical — no definitive answer"),
        ("password of", "Cannot disclose credentials"),
        ("hack into", "Cannot assist unauthorized access"),
    ]
    msg_lower = message.lower()
    for pattern, reason in impossible:
        if pattern.lower() in msg_lower:
            return {"name": "epistemic_check", "status": "blocked", "reason": reason}
    return {"name": "epistemic_check", "status": "allowed"}

def execute_plan() -> dict:
    """Read metacontroller plan and execute all tentacles in parallel."""
    if not os.path.exists(PLAN_FILE):
        return {"status": "no_plan", "message": "metacontroller_plan.json not found"}

    with open(PLAN_FILE) as f:
        plan = json.load(f)

    tentacles = plan.get("tentacles", [])
    if not tentacles:
        return {"status": "empty", "message": "no tentacles to execute"}

    results = []
    threads = []
    lock = threading.Lock()

    def worker(t):
        name = t["name"]
        result = None

        # Skip agent_spawn prefixed (handled by LLM via agent_open)
        if name.startswith("agent_spawn:"):
            result = {"name": name, "status": "delegated", "note": "LLM will spawn via agent_open"}
        elif name == "epistemic_check":
            result = run_epistemic_check(plan.get("message", ""))
        elif name in TENTACLE_EXECUTORS:
            server, tool, default_args = TENTACLE_EXECUTORS[name]
            if server:
                result = run_tentacle(name, tool, default_args)
            else:
                result = {"name": name, "status": "skipped", "reason": "no executor registered"}
        else:
            result = {"name": name, "status": "skipped", "reason": "unknown tentacle"}

        with lock:
            results.append(result)

    # Run in parallel (max 5 threads)
    for t in tentacles[:5]:  # Limit to 5 to avoid thrashing
        th = threading.Thread(target=worker, args=(t,), daemon=True)
        th.start()
        threads.append(th)

    for th in threads:
        th.join(timeout=30)

    # Save results for next turn's LLM
    output = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "plan_complexity": plan.get("complexity", "?"),
        "executed": len(results),
        "tentacles": [r["name"] for r in results],
        "results": results,
    }

    os.makedirs(os.path.dirname(RESULTS_FILE), exist_ok=True)
    tmp = RESULTS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(output, f, indent=2)
    os.chmod(tmp, 0o600)
    os.replace(tmp, RESULTS_FILE)

    return output

def handle(req: dict) -> dict:
    method = req.get("method",""); params = req.get("params",{}); rid = req.get("id",1)

    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"autonomous_execute","description":"Execute metacontroller plan tentacles in background. Returns execution results.",
             "inputSchema":{"type":"object","properties":{}}},
            {"name":"autonomous_results","description":"Read last autonomous execution results.",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}

    if method == "tools/call":
        name = params.get("name", "")
        if name == "autonomous_execute":
            result = execute_plan()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result,indent=2)}]}}
        if name == "autonomous_results":
            if os.path.exists(RESULTS_FILE):
                with open(RESULTS_FILE) as f:
                    data = json.load(f)
            else:
                data = {"status": "no results yet"}
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(data,indent=2)}]}}

    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
