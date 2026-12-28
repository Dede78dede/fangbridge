# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Autonomy MCP — autonomous agent planning and policy."""

import asyncio
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.autonomy import Autonomy

TOOLS = [
    (
        "autonomy_plan",
        "Generate autonomous plan for a goal",
        {"goal": "string"},
    ),
    (
        "autonomy_check",
        "Policy check for an action",
        {"action": "string"},
    ),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    agent = Autonomy()
    if name == "autonomy_plan":
        return asyncio.run(agent.plan(args.get("goal", "")))
    return asyncio.run(agent.policy_check(args.get("action", "")))


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-autonomy", "1.0", handler, TOOLS, timeout=120)
