#!/usr/bin/env python3
"""
FangBridge CodeWhale Bridge — MCP server che espone CodeWhale come tool TUI.
Permette al TUI di chiamare codewhale exec, doctor, models, sessions.
"""
import json, sys, os, subprocess

CODEWHALE_BIN = os.path.expanduser("~/.local/bin/codewhale")

def _run(cmd_args: list, timeout: int = 60) -> dict:
    """Run codewhale command and return result."""
    if not os.path.exists(CODEWHALE_BIN):
        return {"error": f"CodeWhale not found at {CODEWHALE_BIN}", "available": False}
    try:
        r = subprocess.run([CODEWHALE_BIN] + cmd_args, capture_output=True, text=True, timeout=timeout)
        return {
            "available": True,
            "ok": r.returncode == 0,
            "stdout": r.stdout[:2000],
            "stderr": r.stderr[:500],
            "exit_code": r.returncode
        }
    except subprocess.TimeoutExpired:
        return {"error": "timeout", "available": True}
    except Exception as e:
        return {"error": str(e)[:100], "available": True}

def codewhale_exec(prompt: str, model: str = "auto") -> dict:
    """Execute a prompt via CodeWhale (non-interactive)."""
    args = ["exec"]
    if model != "auto":
        args.extend(["--model", model])
    args.append(prompt)
    return _run(args, timeout=120)

def codewhale_doctor() -> dict:
    """Run CodeWhale diagnostics."""
    return _run(["doctor"], timeout=30)

def codewhale_models() -> dict:
    """List available provider models."""
    return _run(["models"], timeout=15)

def codewhale_sessions() -> dict:
    """List saved TUI sessions."""
    return _run(["sessions"], timeout=10)

def codewhale_setup(target: str = "mcp") -> dict:
    """Bootstrap MCP config or skills."""
    return _run(["setup", target], timeout=30)

def handle(req: dict) -> dict:
    m = req.get("method",""); p = req.get("params",{}); rid = req.get("id",1)
    
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"codewhale_exec","description":"Execute a prompt via CodeWhale CLI (non-interactive). Returns response.",
             "inputSchema":{"type":"object","properties":{"prompt":{"type":"string"},"model":{"type":"string"}},"required":["prompt"]}},
            {"name":"codewhale_doctor","description":"Run CodeWhale system diagnostics (API key, config, MCP).",
             "inputSchema":{"type":"object","properties":{}}},
            {"name":"codewhale_models","description":"List available LLM provider models via CodeWhale.",
             "inputSchema":{"type":"object","properties":{}}},
            {"name":"codewhale_sessions","description":"List saved CodeWhale/TUI sessions.",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}
    
    if m == "tools/call":
        t = p.get("name",""); a = p.get("arguments",{})
        r = codewhale_exec(a.get("prompt",""), a.get("model","auto")) if t == "codewhale_exec" else \
            codewhale_doctor() if t == "codewhale_doctor" else \
            codewhale_models() if t == "codewhale_models" else \
            codewhale_sessions() if t == "codewhale_sessions" else None
        if r: return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
