# mypy: ignore-errors
#!/usr/bin/env python3
"""Thin MCP wrapper for fangbridge.agents.system_ops."""

import os
import sys

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.system_ops import SystemOps

TOOLS = [
    ("sys_health", "System health check", {}, []),
    ("sys_predictive", "Predictive system scan", {}, []),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    return str(SystemOps())


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-systemops", "1.0", handler, TOOLS, timeout=30)
