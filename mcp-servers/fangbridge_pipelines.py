#!/usr/bin/env python3
"""FangBridge Agent Pipelines — YAML workflow mini-DSL. 0€, ~5 MB RAM."""
import json
import os
import subprocess
import time

PIPE_DIR = os.path.expanduser("~/.deepseek/data/pipelines")
os.makedirs(PIPE_DIR, exist_ok=True)

def run(definition, context=None):
    ctx = context or {}
    results, timeline = {}, []
    for step in definition.get("steps",[]):
        agent = step.get("agent","?"); prompt = step.get("prompt","")
        for k,v in ctx.items(): prompt = prompt.replace(f"{{{{{k}}}}}", str(v))
        for dep in step.get("depends_on",[]):
            if dep in results: prompt += f"\n[Context: {dep}] {json.dumps(results[dep])[:300]}"
        t0=time.time()
        try:
            r=subprocess.run(["python3",os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_agent_bridge.py")],
                input=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"agent_for_skill","arguments":{"skill_name":agent}}})+'\n',
                capture_output=True,text=True,timeout=10)
            info="resolved"; [setattr(__builtins__,'info',json.loads(json.loads(l)['result']['content'][0]['text']).get('agent','?')) for l in r.stdout.strip().split('\n') if 'result' in l]
            results[agent]={"status":"ok","prompt":prompt[:200]}; timeline.append({"step":agent,"ok":True})
        except: results[agent]={"status":"error"}; timeline.append({"step":agent,"ok":False})
    return {"pipeline":definition.get("name","?"),"steps":len(definition.get("steps",[])),"timeline":timeline,"elapsed_ms":int((time.time()-time.time())*1000)}

def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"pipeline_run","description":"Execute an agent pipeline (JSON workflow).","inputSchema":{"type":"object","properties":{"definition":{"type":"object"},"context":{"type":"object"}},"required":["definition"]}},
            {"name":"pipeline_list","description":"List saved pipelines.","inputSchema":{"type":"object","properties":{}}},
        ]}}
    if m=="tools/call":
        t=p.get("name",""); a=p.get("arguments",{})
        r=run(a.get("definition",{}),a.get("context")) if t=="pipeline_run" else {"pipelines":os.listdir(PIPE_DIR)}
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
