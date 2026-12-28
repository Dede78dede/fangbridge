# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Agent Planner — Semantic planning via Phi-4 (free)."""
import json
import os
import subprocess
import sys

BASE=os.path.expanduser("~/.deepseek/mcp-servers")
ENV={**os.environ}
AVAILABLE=["memory_search","memory_store","unified_search","code_review","code_self_repair","predictive_scan","sentinel_scan","sentinel_backup","stato","prompt_optimize"]
def plan(goal):
    prompt=f"You are an AI planner. Create execution plan. Return JSON: {{\"plan\":[{{\"step\":1,\"tool\":\"tool_name\",\"args\":{{}},\"reason\":\"...\"}}]}}\nGOAL: {goal[:500]}\nTOOLS: {', '.join(AVAILABLE)}"
    try:
        req=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_call","arguments":{"prompt":prompt,"provider":"phi4"}}})
        r=subprocess.run(["python3",f"{BASE}/llm_gateway.py"],input=req+"\n",capture_output=True,text=True,timeout=45,env=ENV)
        for line in r.stdout.strip().split("\n"):
            try:
                resp=json.loads(line)
                if "result" in resp:
                    text=json.loads(resp["result"]["content"][0]["text"]).get("text","{}")
                    try:return json.loads(text)
                    except:return {"plan":[{"step":1,"tool":"unified_search","args":{"query":goal[:100]},"reason":"search"}]}
            except:pass
    except:pass
    return {"plan":[{"step":1,"tool":"memory_search","args":{"query":goal[:100]},"reason":"recall"}],"fallback":True}
def handle(req: dict) -> dict:
    m=req.get("method","");rid=req.get("id",0)
    if m=="tools/list":return{"jsonrpc":"2.0","id":rid,"result":{"tools":[{"name":"planner_plan","description":"Generate semantic plan (Phi-4 free)","inputSchema":{"type":"object","properties":{"goal":{"type":"string"}},"required":["goal"]}}]}}
    elif m=="tools/call":
        p=req.get("params",{});t=p.get("name","");a=p.get("arguments",{})
        if t=="planner_plan":r=plan(a["goal"]);return{"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return{"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}
def main() -> None:
    for l in sys.stdin:
        if not l.strip():continue
        try:r=json.loads(l);sys.stdout.write(json.dumps(handle(r))+"\n");sys.stdout.flush()
        except Exception as e:sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n");sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
