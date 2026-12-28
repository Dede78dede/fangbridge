#!/usr/bin/env python3
"""FangBridge Export MCP — export memory + config as JSON."""

import os
import sys

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.memory import get_memory
from fangbridge.core.memory_tiers import get_tiered_memory
from fangbridge.core.semantic_cache import get_cache
from fangbridge.utils.config_loader import cfg

TOOLS = [
    (
        "export_memory",
        "Export all memory tiers + cache + classic memory as JSON",
        {},
        None,
    ),
    (
        "export_config",
        "Export current FangBridge configuration as JSON",
        {},
        None,
    ),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    if name == "export_memory":
        try:
            mem = get_tiered_memory()
            cache = get_cache()
            classic = get_memory()
            return {
                "tiers": mem.stats(),
                "l0_entries": mem.get_l0(limit=100),
                "cache": cache.stats(),
                "classic": str(type(classic).__name__),
            }
        except Exception as e:
            return {"error": str(e)}
    return cfg.all()


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-export", "1.0", handler, TOOLS, timeout=60)
