# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Session Manager — Auto-save a Engram dopo ogni azione significativa.
Chiama engram via MCP per salvare contesto, decisioni, scoperte.
"""
import json
import subprocess
import sys
import time

ENGRAM_BIN = "/home/linuxbrew/.linuxbrew/bin/engram"

def engram_call(method, params=None):
    """Call engram via MCP stdio."""
    req = {"jsonrpc":"2.0","id":1,"method":method,"params":params or {}}
    try:
        r = subprocess.run([ENGRAM_BIN, "mcp"], input=json.dumps(req)+"\n", capture_output=True, text=True, timeout=10)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return resp["result"]
            except: pass
        return None
    except: return None

def save_observation(title, type_, content, scope="project"):
    """Save a single observation to Engram."""
    params = {
        "title": title,
        "type": type_,
        "content": content,
        "scope": scope,
        "project": "utente"
    }
    return engram_call("tools/call", {"name":"mem_save","arguments":params})

def save_context(summary, data=None):
    """Save session context to Engram."""
    params = {
        "session_id": f"fangbridge-{int(time.time())}",
        "summary": summary,
        "data": data or {}
    }
    return engram_call("tools/call", {"name":"db_context_save","arguments":params})

def session_end(summary):
    """Mark session as completed with summary."""
    params = {
        "content": summary
    }
    return engram_call("tools/call", {"name":"mem_session_summary","arguments":params})

def handle(req: dict) -> dict:
    m=req.get("method",""); rid=req.get("id",0)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"save_observation","description":"Save a key observation (decision, bugfix, discovery)","inputSchema":{"type":"object","properties":{"title":{"type":"string"},"type":{"type":"string"},"content":{"type":"string"}},"required":["title","type","content"]}},
            {"name":"save_context","description":"Save session context snapshot","inputSchema":{"type":"object","properties":{"summary":{"type":"string"},"data":{"type":"object"}},"required":["summary"]}},
            {"name":"session_end","description":"End session with structured summary","inputSchema":{"type":"object","properties":{"summary":{"type":"string"}},"required":["summary"]}},
        ]}}
    elif m=="tools/call":
        p=req.get("params",{}); t=p.get("name",""); a=p.get("arguments",{})
        if t=="save_observation":
            ok = save_observation(a["title"], a["type"], a["content"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"saved":bool(ok)})}]}}
        elif t=="save_context":
            ok = save_context(a["summary"], a.get("data"))
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"saved":bool(ok)})}]}}
        elif t=="session_end":
            ok = session_end(a["summary"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"saved":bool(ok)})}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    for line in sys.stdin:
        if not line.strip(): continue
        try:
            req=json.loads(line); resp=handle(req)
            sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
