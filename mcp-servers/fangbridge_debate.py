# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Debate MCP — multi-agent debate (Proponent vs Opponent → Moderator)."""
import json, sys, os, asyncio
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.patterns.debate import DebateChain

def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)
    
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "debate_run", "description": "Run multi-agent debate on a topic",
             "inputSchema": {"type": "object", "properties": {
                 "topic": {"type": "string"}, "rounds": {"type": "integer", "default": 2}},
                 "required": ["topic"]}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        
        if name == "debate_run":
            topic = args.get("topic", "")
            rounds = args.get("rounds", 2)
            chain = DebateChain(rounds=rounds)
            result = asyncio.run(chain.run(topic))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(result)}]}}
    
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown: {method}"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
