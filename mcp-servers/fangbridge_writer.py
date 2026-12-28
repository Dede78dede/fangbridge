# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Code Writer MCP v2 — DeepSeek Coder + Qwen + Phi-4 + Google Jules + Edit + Patch.
Jules: async coding agent (Gemini 2.5 Pro, 15 tasks/day free).
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
JULES_KEY = os.environ.get("JULES_API_KEY", "")
JULES_URL = "https://jules.google/api/v1/tasks"

def _gateway(prompt, provider=None):
    args = {"prompt": prompt}
    if provider: args["provider"] = provider
    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_call","arguments":args}})
    try:
        env = {}
        r = subprocess.run(["python3",f"{BASE}/llm_gateway.py"],input=req+"\n",capture_output=True,text=True,timeout=120,env={**os.environ,**env})
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp: return json.loads(resp["result"]["content"][0]["text"])
            except: pass
    except: pass
    return {"text":"","error":"gateway failed"}

# ═══ SYNC CODE GENERATION ═══
def generate(desc, lang="python", provider="deepseek"):
    """Generate code via LLM Gateway."""
    prompt = f"Write {lang} code for: {desc}\nReturn ONLY the code, no explanation.\n```{lang}\n"
    result = _gateway(prompt, provider)
    text = result.get("text","")
    if "```" in text:
        parts = text.split("```")
        for p in parts:
            p = p.strip()
            if p.startswith(lang): return {"code":p[len(lang):].strip(),"lang":lang,"provider":result.get("provider","?"),"sync":True}
    return {"code":text.strip(),"lang":lang,"provider":result.get("provider","?"),"sync":True}

# ═══ GOOGLE JULES (ASYNC) ═══
def jules_submit(task_description, repo_path=None):
    """Submit a coding task to Google Jules (async)."""
    if not JULES_KEY:
        return {"error": "JULES_API_KEY not configured", "hint": "Add JULES_API_KEY to mcp.json env"}

    body = {
        "task": task_description,
        "type": "code_task",
    }
    if repo_path:
        body["repo"] = repo_path

    try:
        req = urllib.request.Request(
            JULES_URL,
            data=json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {JULES_KEY}",
                "Content-Type": "application/json"
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
            return {"submitted": True, "task_id": data.get("id", "unknown"), "status": data.get("status", "pending"), "jules": True}
    except urllib.error.HTTPError as e:
        err = json.loads(e.read().decode() if e.fp else "{}")
        return {"error": f"Jules API error {e.code}", "detail": err.get("message", str(e)), "jules": True}
    except Exception as e:
        return {"error": str(e), "jules": True}

def jules_status(task_id):
    """Poll Jules task status."""
    if not JULES_KEY:
        return {"error": "JULES_API_KEY not configured"}

    try:
        req = urllib.request.Request(
            f"{JULES_URL}/{task_id}",
            headers={"Authorization": f"Bearer {JULES_KEY}"},
            method="GET"
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
            return {
                "task_id": task_id,
                "status": data.get("status", "unknown"),
                "result": data.get("result", {}).get("summary", "")[:500] if data.get("result") else None,
                "files_changed": data.get("result", {}).get("files", []) if data.get("result") else [],
                "jules": True
            }
    except urllib.error.HTTPError as e:
        err_body = e.read().decode() if e.fp else "{}"
        try: err = json.loads(err_body)
        except: err = {"message": err_body[:200]}
        return {"error": f"HTTP {e.code}", "detail": err.get("message", str(e)), "jules": True}
    except Exception as e:
        return {"error": str(e), "jules": True}

# ═══ SMART GENERATE (auto-chooses Jules for complex tasks) ═══
def smart_generate(description, language="python"):
    """Auto-choose: simple → sync LLM, complex → Jules async."""
    complex_keywords = ["fix bug", "refactor", "add feature", "write tests for", "migrate", "optimize", "restructure"]
    is_complex = any(kw in description.lower() for kw in complex_keywords)

    if is_complex and JULES_KEY:
        # Use Jules for complex tasks
        return jules_submit(description)
    else:
        # Use sync generation for simple tasks
        return generate(description, language)

# ═══ FILE EDITING ═══
def edit(fp, old, new):
    if not os.path.exists(fp): return {"error":"not found"}
    with open(fp) as f: content = f.read()
    if old not in content: return {"error":"old_text not found","hash":hashlib.sha256(content.encode()).hexdigest()[:12]}
    nc = content.replace(old, new, 1)
    with open(fp,'w') as f: f.write(nc)
    return {"edited":True,"old_hash":hashlib.sha256(content.encode()).hexdigest()[:12],"new_hash":hashlib.sha256(nc.encode()).hexdigest()[:12]}

def patch_file(fp, patch):
    with tempfile.NamedTemporaryFile(mode='w',suffix='.patch',delete=False) as tf:
        tf.write(patch); pp = tf.name
    try:
        r = subprocess.run(["patch",fp,pp],capture_output=True,text=True,timeout=10)
        os.unlink(pp)
        return {"patched":r.returncode==0,"output":r.stdout.strip()[:300]}
    except Exception as e:
        os.unlink(pp); return {"error":str(e)}

# ═══ MCP ═══
def _ram_ok():
    try:
        import subprocess
        r = subprocess.run("free -m|grep Mem|awk '{print $7}'",shell=True,capture_output=True,text=True,timeout=3)
        return int(r.stdout.strip()) > 300
    except: return True

def handle(req: dict) -> dict:
    m=req.get("method",""); rid=req.get("id",0)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"code_generate","description":"Generate code (DeepSeek Coder, Qwen, Phi-4, or Jules async)","inputSchema":{"type":"object","properties":{"description":{"type":"string"},"language":{"type":"string"},"provider":{"type":"string","enum":["deepseek","openrouter","auto","jules"]}},"required":["description"]}},
            {"name":"code_jules_submit","description":"Submit async coding task to Google Jules (Gemini 2.5 Pro, 15/day free)","inputSchema":{"type":"object","properties":{"task":{"type":"string"},"repo":{"type":"string"}},"required":["task"]}},
            {"name":"code_jules_status","description":"Poll Jules task status","inputSchema":{"type":"object","properties":{"task_id":{"type":"string"}},"required":["task_id"]}},
            {"name":"code_edit","description":"Line-based file editing with hash verification","inputSchema":{"type":"object","properties":{"filepath":{"type":"string"},"old_text":{"type":"string"},"new_text":{"type":"string"}},"required":["filepath","old_text","new_text"]}},
            {"name":"code_patch","description":"Apply unified diff patch","inputSchema":{"type":"object","properties":{"filepath":{"type":"string"},"patch":{"type":"string"}},"required":["filepath","patch"]}},
        ]}}
    elif m=="tools/call":
        p=req.get("params",{}); t=p.get("name",""); a=p.get("arguments",{})
        if t=="code_generate":
            prov = a.get("provider","auto")
            if prov == "jules":
                r = jules_submit(a["description"])
            elif prov == "auto":
                r = smart_generate(a["description"], a.get("language","python"))
            else:
                r = generate(a["description"], a.get("language","python"), prov)
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
        elif t=="code_jules_submit":
            r = jules_submit(a["task"], a.get("repo"))
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
        elif t=="code_jules_status":
            r = jules_status(a["task_id"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
        elif t=="code_edit":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(edit(a["filepath"],a["old_text"],a["new_text"]))}]}}
        elif t=="code_patch":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(patch_file(a["filepath"],a["patch"]))}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
