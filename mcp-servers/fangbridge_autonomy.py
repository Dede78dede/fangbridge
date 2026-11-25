# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Autonomy MCP — autonomous agent planning and policy."""
import json, sys, os, asyncio
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.autonomy import Autonomy

def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)
    
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "autonomy_plan", "description": "Generate autonomous plan for a goal",
             "inputSchema": {"type": "object", "properties": {"goal": {"type": "string"}}, "required": ["goal"]}},
            {"name": "autonomy_check", "description": "Policy check for an action",
             "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}}, "required": ["action"]}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        agent = Autonomy()
        
        if name == "autonomy_plan":
            result = asyncio.run(agent.plan(args.get("goal", "")))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(result)}]}}
        
        if name == "autonomy_check":
            result = asyncio.run(agent.policy_check(args.get("action", "")))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(result)}]}}
    
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown: {method}"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
