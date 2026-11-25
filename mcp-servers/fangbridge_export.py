#!/usr/bin/env python3
"""FangBridge Export MCP — export memory + config as JSON."""
import json, sys, os
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.memory_tiers import get_tiered_memory
from fangbridge.core.semantic_cache import get_cache
from fangbridge.utils.config_loader import cfg
from fangbridge.core.memory import get_memory

def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)
    
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "export_memory", "description": "Export all memory tiers + cache + classic memory as JSON",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "export_config", "description": "Export current FangBridge configuration as JSON",
             "inputSchema": {"type": "object", "properties": {}}},
        ]}}
    
    if method == "tools/call":
        name = params.get("name", "")
        
        if name == "export_memory":
            try:
                mem = get_tiered_memory()
                cache = get_cache()
                classic = get_memory()
                data = {
                    "tiers": mem.stats(),
                    "l0_entries": mem.get_l0(limit=100),
                    "cache": cache.stats(),
                    "classic": str(type(classic).__name__),
                }
            except Exception as e:
                data = {"error": str(e)}
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(data)}]}}
        
        if name == "export_config":
            data = cfg.all()
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(data)}]}}
    
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown method"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
