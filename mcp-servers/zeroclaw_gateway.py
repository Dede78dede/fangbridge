# mypy: ignore-errors
#!/usr/bin/env python3
"""ZeroClaw Gateway — Multi-channel bridge (Telegram, Discord, stdout)."""
import json, sys, os, subprocess

CHANNELS = {
    "stdout": lambda msg: print(msg),
}

def notify(message: str, channel: str = "stdout") -> dict:
    """Send notification to a channel."""
    handler = CHANNELS.get(channel)
    if handler:
        try:
            handler(f"[ZeroClaw] {message}")
            return {"sent": True, "channel": channel}
        except Exception as e:
            return {"sent": False, "error": str(e)}
    return {"sent": False, "error": f"Unknown channel: {channel}"}

def handle(req: dict) -> dict:
    m = req.get("method", ""); rid = req.get("id", 0)
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "zclaw_notify", "description": "Send notification to a channel",
             "inputSchema": {"type": "object", "properties": {
                 "message": {"type": "string"}, "channel": {"type": "string"}
             }, "required": ["message"]}},
            {"name": "zclaw_channels", "description": "List available channels",
             "inputSchema": {"type": "object"}},
        ]}}
    elif m == "tools/call":
        p = req.get("params", {}); t = p.get("name", ""); a = p.get("arguments", {})
        if t == "zclaw_notify":
            r = notify(a.get("message", ""), a.get("channel", "stdout"))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(r)}]}}
        elif t == "zclaw_channels":
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(list(CHANNELS.keys()))}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Not found"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
