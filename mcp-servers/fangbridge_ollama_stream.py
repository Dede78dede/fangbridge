#!/usr/bin/env python3
"""Ollama SSE Proxy — transforms Ollama /api/generate (streaming) into SSE for TUI Gateway.
Start: python3 ollama_sse_proxy.py (listens on :11435, proxies to :11434)"""
import json, sys, urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"

def stream_generate(model: str, prompt: str):
    """Stream generation token-by-token as SSE."""
    data = json.dumps({"model": model, "prompt": prompt, "stream": True}).encode()
    req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        for line in r:
            try:
                chunk = json.loads(line.decode())
                token = chunk.get("response", "")
                if token:
                    yield f"data: {json.dumps({'token': token})}\n\n"
                if chunk.get("done"):
                    yield f"data: {json.dumps({'done': True})}\n\n"
                    break
            except: pass

def handle_stream(prompt: str, provider: str = "ollama_local") -> str:
    """Return SSE stream as concatenated string (TUI-optimized)."""
    model = "gemma3:1b"
    if provider == "ollama_local" and len(prompt.split()) <= 10:
        model = "qwen2.5:0.5b"  # faster for short prompts
    
    chunks = []
    for sse in stream_generate(model, prompt):
        chunks.append(sse)
    
    return "".join(chunks)

def handle(req):
    method = req.get("method", ""); rid = req.get("id", 1)
    params = req.get("params", {})
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "ollama_stream", "description": "Stream Ollama response via SSE. Token-by-token. Supports qwen2.5:0.5b (fast) and gemma3:1b (quality). 0 token cost.",
             "inputSchema": {"type": "object", "properties": {"prompt": {"type": "string"}, "provider": {"type": "string"}}, "required": ["prompt"]}}]}}
    if method == "tools/call" and params.get("name") == "ollama_stream":
        stream = handle_stream(params["arguments"]["prompt"], params["arguments"].get("provider", "ollama_local"))
        return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": stream}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
