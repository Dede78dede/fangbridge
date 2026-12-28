# mypy: ignore-errors
#!/usr/bin/env python3
"""PicoClaw Agent — Lightweight AI agent for edge devices."""
import json
import os
import subprocess


def health() -> dict:
    """Check device health."""
    mem = subprocess.run("free -h | grep Mem | awk '{print $3"/"$2}'",
                        shell=True, capture_output=True, text=True).stdout.strip()
    return {"status": "ok", "memory": mem, "agent": "PicoClaw v0.1"}

def edge_infer(prompt: str) -> dict:
    """Lightweight edge inference (uses local model if available)."""
    if os.path.exists("/path/to/fangbridge/models/all-MiniLM-L6-v2.onnx"):
        return {"engine": "ONNX", "dim": 384}
    return {"engine": "fallback", "method": "hash"}

def handle(req: dict) -> dict:
    m = req.get("method", ""); rid = req.get("id", 0)
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "pico_health", "description": "Device health check",
             "inputSchema": {"type": "object"}},
            {"name": "pico_infer", "description": "Edge inference",
             "inputSchema": {"type": "object", "properties": {"prompt": {"type": "string"}}, "required": ["prompt"]}},
        ]}}
    elif m == "tools/call":
        p = req.get("params", {}); t = p.get("name", ""); a = p.get("arguments", {})
        if t == "pico_health":
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(health())}]}}
        elif t == "pico_infer":
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(edge_infer(a.get("prompt", "")))}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Not found"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
