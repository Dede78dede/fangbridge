#!/usr/bin/env python3
"""FangBridge Agent Spawner — Auto-spawns ECC agents for high-confidence skills."""
import json
import os

AGENTS_FILE = os.path.expanduser("~/.deepseek/data/skill_agents.json")
DETECT_FILE = os.path.expanduser("~/.deepseek/data/skill_detection.json")
QUEUE_FILE = os.path.expanduser("~/.deepseek/data/agent_spawn_queue.json")
AUTO_SPAWN_THRESHOLD = 0.35  # Lowered from 0.50 for more auto-spawns

def agent_spawn_queue() -> dict:
    if not os.path.exists(AGENTS_FILE) or not os.path.exists(DETECT_FILE):
        return {"queue": [], "message": "No detection data yet"}
    with open(DETECT_FILE) as f: det = json.load(f)
    with open(AGENTS_FILE) as f: agents = json.load(f)
    queue = []
    for skill, info in agents.items():
        for s in det.get('activate', []):
            if s['name'] == skill:
                conf = s.get('confidence', 0)
                ao = info.get('agent_open', {})
                queue.append({
                    "skill": skill, "confidence": conf,
                    "agent": info['agent'],
                    "auto_spawn": conf >= AUTO_SPAWN_THRESHOLD,
                    "agent_open_call": ao
                })
    with open(QUEUE_FILE, 'w') as f:
        json.dump(queue, f, indent=2)
    auto_count = sum(1 for q in queue if q['auto_spawn'])
    return {"queue": queue, "total": len(queue),
            "auto_spawn_ready": auto_count, "threshold": AUTO_SPAWN_THRESHOLD,
            "message": f"LLM: call agent_open() for {auto_count} agent(s) at turn start"}

def handle(req: dict) -> dict:
    method = req.get("method",""); params = req.get("params",{}); rid = req.get("id",1)
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"agent_spawn_queue","description":"Generate spawn queue from detected skills. Auto-spawn threshold: 0.50.",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}
    if method == "tools/call" and params.get("name") == "agent_spawn_queue":
        result = agent_spawn_queue()
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
