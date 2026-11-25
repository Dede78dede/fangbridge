#!/usr/bin/env python3
"""FangBridge Predictive Skill Prefetch — Co-occurrence matrix. 0€, ~10 MB RAM."""
import json, os, time
from collections import defaultdict, Counter

HIST = os.path.expanduser("~/.deepseek/data/skill_detection_history.json")
COOC = os.path.expanduser("~/.deepseek/data/skill_cooccurrence.json")

def build():
    if not os.path.exists(HIST): return {"error": "No detection history yet"}
    with open(HIST) as f: history = json.load(f)
    cooc, cnt = defaultdict(Counter), Counter()
    for entry in history:
        skills = [s["name"] if isinstance(s,dict) else s for s in entry.get("activate",[])]
        for s in skills: cnt[s] += 1
        for i, s1 in enumerate(skills):
            for s2 in skills[i+1:]: cooc[s1][s2] += 1; cooc[s2][s1] += 1
    matrix = {s: {"co_occurring":dict(n.most_common(10)),"total":sum(n.values()),"freq":cnt.get(s,0)} for s,n in cooc.items()}
    result = {"built_at":time.time(),"skills":len(cnt),"detections":len(history),"matrix":matrix,"top":cnt.most_common(10)}
    with open(COOC,'w') as f: json.dump(result,f,indent=2)
    return result

def predict(current, top_k=3):
    if not os.path.exists(COOC): return {"error":"Run build first"}
    with open(COOC) as f: matrix = json.load(f).get("matrix",{})
    cand = Counter()
    for s in current:
        if s in matrix:
            for n,c in matrix[s].get("co_occurring",{}).items():
                if n not in current: cand[n] += c
    return {"current":current,"predicted":[s[0] for s in cand.most_common(top_k)]}

def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"predictive_build","description":"Build co-occurrence matrix from skill detection history.","inputSchema":{"type":"object","properties":{}}},
            {"name":"predictive_next","description":"Predict next skills given current ones.","inputSchema":{"type":"object","properties":{"current_skills":{"type":"array","items":{"type":"string"}},"top_k":{"type":"integer"}},"required":["current_skills"]}},
        ]}}
    if m=="tools/call":
        t=p.get("name",""); a=p.get("arguments",{})
        r=build() if t=="predictive_build" else predict(a.get("current_skills",[]),a.get("top_k",3))
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

import sys as _s
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
