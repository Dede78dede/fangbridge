#!/usr/bin/env python3
"""FangBridge Hands Proactive — health pulse, pre-fetch, token alerts. 0 token cost."""
import json
import os
import subprocess
import time
import urllib.request

GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
OLLAMA_URL = "http://localhost:11434/api/tags"
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_KEY}"
BASE = os.path.expanduser("~/.deepseek/mcp-servers")

def check_gemini() -> dict:
    """Verify Gemini API reachability."""
    try:
        data = json.dumps({"contents":[{"parts":[{"text":"ping"}]}]}).encode()
        req = urllib.request.Request(GEMINI_URL, data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return {"reachable": True, "status": r.status}
    except Exception as e:
        return {"reachable": False, "error": str(e)[:100]}

def check_ollama() -> dict:
    """Verify Ollama is running and list models."""
    try:
        with urllib.request.urlopen(OLLAMA_URL, timeout=5) as r:
            data = json.loads(r.read())
            models = [m["name"] for m in data.get("models", [])]
            return {"reachable": True, "models": models, "count": len(models)}
    except Exception as e:
        return {"reachable": False, "error": str(e)[:100]}

def pre_fetch_engram() -> dict:
    """Pre-fetch recent Engram entries for context warm-up."""
    try:
        r = subprocess.run(
            ["/home/linuxbrew/.linuxbrew/bin/engram", "search", "--query", "*", "--limit", "5", "--format", "json"],
            capture_output=True, text=True, timeout=10
        )
        if r.returncode == 0:
            entries = json.loads(r.stdout) if r.stdout.strip() else []
            return {"fetched": len(entries), "latest": entries[0]["title"] if entries else "none"}
        return {"fetched": 0, "error": r.stderr[:100]}
    except FileNotFoundError:
        return {"fetched": 0, "error": "engram binary not found"}
    except Exception as e:
        return {"fetched": 0, "error": str(e)[:100]}

def token_budget_check() -> dict:
    """Estimate token usage from last 24h of logs."""
    try:
        log_dir = os.path.expanduser("~/.deepseek/logs")
        total_lines = 0
        cutoff = time.time() - 86400
        for f in os.listdir(log_dir):
            if f.endswith(".log"):
                fp = os.path.join(log_dir, f)
                if os.path.getmtime(fp) > cutoff:
                    with open(fp) as fh:
                        total_lines += sum(1 for _ in fh)
        est_tokens = total_lines * 3  # rough: ~3 tokens per log line
        budget_warning = est_tokens > 50000
        return {
            "est_tokens_24h": est_tokens,
            "budget_warning": budget_warning,
            "message": "High usage, consider Ollama routing" if budget_warning else "Normal"
        }
    except Exception as e:
        return {"error": str(e)[:100]}

def check_hf_space() -> dict:
    """Check if HuggingFace Space is online."""
    try:
        req = urllib.request.Request("https://huggingface.co/spaces/example-owner/fangbridge-webui",
                                     headers={"User-Agent": "FangBridge/8.2.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return {"reachable": True, "status": r.status, "url": "https://huggingface.co/spaces/example-owner/fangbridge-webui"}
    except Exception as e:
        return {"reachable": False, "error": str(e)[:100], "url": "https://huggingface.co/spaces/example-owner/fangbridge-webui"}

def health_pulse() -> dict:
    """Full health pulse for proactive monitoring."""
    return {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "gemini": check_gemini(),
        "ollama": check_ollama(),
        "engram_prefetch": pre_fetch_engram(),
        "token_budget": token_budget_check(),
        "hf_space": check_hf_space(),
        "recommendation": "Ollama OK → route short prompts locally" if check_ollama()["reachable"] else "Use Gemini FREE for all prompts"
    }

def handle(req: dict) -> dict:
    method = req.get("method",""); params = req.get("params",{}); rid = req.get("id",1)
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"health_pulse","description":"Proactive health check: Gemini, Ollama, Engram pre-fetch, token budget. 0 token cost.",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}
    if method == "tools/call":
        name = params.get("name","")
        if name == "health_pulse":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(health_pulse())}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
