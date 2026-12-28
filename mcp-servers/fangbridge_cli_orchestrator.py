# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge CLI Orchestrator - Invoke external AI coding tools.
Supports: Claude Code, Codex CLI, Aider, Gemini CLI. Inspired by CAP Protocol."""
import json
import os
import subprocess
import sys

from fangbridge_rate_limiter import rate_check


# Detect available CLI tools
def detect_tools():
    tools = {}
    for name, cmd in [("claude","claude"), ("codex","codex"), ("aider","aider"), ("gemini_cli","gemini"), ("cursor","cursor")]:
        r = subprocess.run(["which", cmd], capture_output=True, text=True)
        tools[name] = r.returncode == 0
    return tools

def invoke_claude(prompt, workdir=None, file_path=None):
    """Invoke Claude Code CLI."""
    cmd = ["claude", "-p", prompt]
    if file_path:
        cmd.extend(["--file", file_path])
    cwd = workdir or os.path.expanduser("~/.deepseek")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd=cwd)
        return {"ok": r.returncode == 0, "stdout": r.stdout[:3000], "stderr": r.stderr[:500]}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def invoke_codex(prompt, workdir=None):
    """Invoke Codex CLI (OpenAI)."""
    cmd = ["codex", "exec", "--prompt", prompt]
    cwd = workdir or os.path.expanduser("~/.deepseek")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd=cwd)
        return {"ok": r.returncode == 0, "stdout": r.stdout[:3000], "stderr": r.stderr[:500]}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def invoke_aider(prompt, workdir=None, file_path=None):
    """Invoke Aider AI coding assistant."""
    cmd = ["aider", "--message", prompt, "--no-git"]
    if file_path:
        cmd.extend(["--file", file_path])
    cwd = workdir or os.path.expanduser("~/.deepseek")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180, cwd=cwd)
        return {"ok": r.returncode == 0, "stdout": r.stdout[:3000], "stderr": r.stderr[:500]}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def invoke_gemini_cli(prompt, file_path=None):
    """Invoke Gemini CLI."""
    cmd = ["gemini", "-p", prompt]
    if file_path:
        cmd.extend(["-f", file_path])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        return {"ok": r.returncode == 0, "stdout": r.stdout[:3000], "stderr": r.stderr[:500]}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def orchestrate_multi(tasks):
    """Orchestrate multiple CLI tools in parallel for different tasks."""
    import concurrent.futures
    import threading
    import time

    results = {}
    lock = threading.Lock()

    def run_task(task_id, tool, prompt, file_path=None):
        if tool == "claude":
            r = invoke_claude(prompt, file_path=file_path)
        elif tool == "codex":
            r = invoke_codex(prompt)
        elif tool == "aider":
            r = invoke_aider(prompt, file_path=file_path)
        elif tool == "gemini_cli":
            r = invoke_gemini_cli(prompt, file_path=file_path)
        else:
            r = {"ok": False, "error": f"Unknown tool: {tool}"}
        with lock:
            results[task_id] = {"tool": tool, "result": r}

    start = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futures = []
        for task in tasks:
            f = ex.submit(run_task, task["id"], task["tool"], task["prompt"], task.get("file"))
            futures.append(f)
        concurrent.futures.wait(futures, timeout=300)

    elapsed = round(time.time() - start, 1)
    return {"tasks": len(tasks), "elapsed_s": elapsed, "results": results}

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if not rate_check(req.get("client_ip","127.0.0.1")):
        return {"jsonrpc":"2.0","id":rid,"error":{"code":429,"message":"Too Many Requests"}}
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"cli_detect","description":"Detect available AI CLI tools","inputSchema":{"type":"object"}},
            {"name":"cli_invoke","description":"Invoke AI CLI tool (claude/codex/aider/gemini_cli)","inputSchema":{"type":"object","properties":{"tool":{"type":"string"},"prompt":{"type":"string"},"file":{"type":"string"}},"required":["tool","prompt"]}},
            {"name":"cli_orchestrate","description":"Orchestrate multiple CLI tools in parallel","inputSchema":{"type":"object","properties":{"tasks":{"type":"array"}},"required":["tasks"]}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name",""); a = p.get("arguments",{})
        if t == "cli_detect": r = detect_tools(); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "cli_invoke":
            tool = a["tool"]
            prompt = a["prompt"]
            fpath = a.get("file")
            if tool == "claude": r = invoke_claude(prompt, file_path=fpath)
            elif tool == "codex": r = invoke_codex(prompt)
            elif tool == "aider": r = invoke_aider(prompt, file_path=fpath)
            elif tool == "gemini_cli": r = invoke_gemini_cli(prompt, file_path=fpath)
            else: r = {"ok": False, "error": f"Unknown tool: {tool}"}
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "cli_orchestrate": r = orchestrate_multi(a["tasks"]); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    for l in sys.stdin:
        if not l.strip(): continue
        try: req=json.loads(l); sys.stdout.write(json.dumps(handle(req))+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
