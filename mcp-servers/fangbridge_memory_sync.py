# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Memory Sync MCP — distributed memory pub/sub."""

import json
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.memory_sync import get_sync


def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "sync_status",
                        "description": "Get sync status (mode, node, channels)",
                    },
                    {
                        "name": "sync_publish",
                        "description": "Publish to a sync channel",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "channel": {"type": "string"},
                                "data": {"type": "object"},
                            },
                            "required": ["channel"],
                        },
                    },
                    {
                        "name": "sync_subscribe",
                        "description": "Subscribe to a sync channel",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"channel": {"type": "string"}},
                            "required": ["channel"],
                        },
                    },
                ]
            },
        }

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        sync = get_sync()

        if name == "sync_status":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(sync.status())}]
                },
            }

        if name == "sync_publish":
            sync.publish(args["channel"], args.get("data", {}))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"published": args["channel"]}),
                        }
                    ]
                },
            }

        if name == "sync_subscribe":
            sync.subscribe(args["channel"], lambda d: None)
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"subscribed": args["channel"]}),
                        }
                    ]
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": f"Unknown: {method}"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
