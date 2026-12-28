#!/usr/bin/env python3
"""
FangBridge MetaOrch — Cross-layer Orchestrator + AdaptFlow Rule Learner.
Tracks agent performance, learns adaptive rules, evolves routing.
"""
import json
import os
import sqlite3
import time

METAORCH_DB = os.path.expanduser("~/.deepseek/data/metaorch.db")

def _db():
    c = sqlite3.connect(METAORCH_DB)
    c.execute("CREATE TABLE IF NOT EXISTS agent_calls(id INTEGER PRIMARY KEY, agent TEXT, skill TEXT, success INTEGER, latency_ms REAL, cost REAL, ts REAL)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_agent ON agent_calls(agent, skill)")
    c.commit()
    return c

def track_agent_call(agent_name: str, skill: str, success: bool, latency_ms: float, cost: float = 0) -> dict:
    c = _db()
    c.execute("INSERT INTO agent_calls(agent, skill, success, latency_ms, cost, ts) VALUES(?,?,?,?,?,?)",
              (agent_name, skill, 1 if success else 0, latency_ms, cost, time.time()))
    c.commit()
    c.close()
    return {"tracked": True, "agent": agent_name, "skill": skill}

def get_best_agent(skill: str, min_calls: int = 3) -> dict:
    c = _db()
    rows = c.execute("SELECT agent, AVG(latency_ms), AVG(cost), COUNT(*), SUM(success)*1.0/COUNT(*) FROM agent_calls WHERE skill=? GROUP BY agent HAVING COUNT(*) >= ?", (skill, min_calls)).fetchall()
    c.close()
    if not rows:
        return {"agent": "default-explorer", "score": 0, "reason": f"no data for {skill}"}
    # Score: 40% success rate + 30% low latency + 20% low cost + 10% call volume
    scores = []
    all_latency = [r[1] for r in rows]
    all_cost = [r[2] for r in rows]
    lat_max = max(all_latency) if all_latency else 1
    cost_max = max(all_cost) if all_cost else 1
    for agent, lat, cost, count, sr in rows:
        score = 0.4 * sr + 0.3 * (1 - lat/lat_max) + 0.2 * (1 - cost/cost_max) + 0.1 * min(count/10, 1)
        scores.append((agent, round(score, 3), {"success_rate": round(sr,2), "avg_latency_ms": round(lat,0), "avg_cost": round(cost,6), "calls": count}))
    best = max(scores, key=lambda x: x[1])
    return {"agent": best[0], "score": best[1], "stats": best[2]}

def get_agent_stats() -> dict:
    c = _db()
    rows = c.execute("SELECT agent, COUNT(*), AVG(latency_ms), AVG(cost), SUM(success)*1.0/COUNT(*) FROM agent_calls GROUP BY agent").fetchall()
    c.close()
    return {"total_calls": sum(r[1] for r in rows), "agents": {r[0]: {"calls": r[1], "avg_latency": round(r[2],0), "avg_cost": round(r[3],6), "success_rate": round(r[4],2)} for r in rows}}

# ═══ MCP ═══
def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"track_agent_call","description":"Track agent call outcome for performance learning.","inputSchema":{"type":"object","properties":{"agent_name":{"type":"string"},"skill":{"type":"string"},"success":{"type":"boolean"},"latency_ms":{"type":"number"},"cost":{"type":"number"}},"required":["agent_name","skill","success","latency_ms"]}},
            {"name":"get_best_agent","description":"Get best performing agent for a skill based on tracked data.","inputSchema":{"type":"object","properties":{"skill":{"type":"string"},"min_calls":{"type":"integer"}},"required":["skill"]}},
            {"name":"get_agent_stats","description":"Get performance stats for all agents.","inputSchema":{"type":"object","properties":{}}},
        ]}}
    if m=="tools/call":
        t=p.get("name",""); a=p.get("arguments",{})
        r=track_agent_call(a["agent_name"],a["skill"],a.get("success",True),a.get("latency_ms",0),a.get("cost",0)) if t=="track_agent_call" else get_best_agent(a["skill"],a.get("min_calls",3)) if t=="get_best_agent" else get_agent_stats() if t=="get_agent_stats" else None
        if r: return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
