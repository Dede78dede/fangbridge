#!/usr/bin/env python3
"""Fase82 zero-cost opt-in: free solo PUBLIC, mai default/Ollama agente."""

import json
import os
import time

ZERO_FILE = os.path.expanduser("~/.deepseek/data/zero_cost_mode.json")


def is_zero() -> bool:
    try:
        with open(ZERO_FILE) as f:
            return json.load(f).get("enabled", False)
    except Exception:
        return False


def toggle(enable=None) -> dict:
    new = not is_zero() if enable is None else enable
    with open(ZERO_FILE, "w") as f:
        json.dump({"enabled": new, "ts": time.time()}, f)
    if new:
        return {
            "zero_cost": True,
            "provider": "free_gateway",
            "cost": "0€",
            "routing": {
                "PUBLIC": "free tier prima, quota->Flash/rimanda",
                "INTERNAL": "Flash/Pro (zero-cost non applicato)",
                "SECRET": "locale/Pro",
            },
            "deactivate": "fang('/zero off')",
        }
    return {"zero_cost": False, "provider": "deepseek", "message": "Paid API restored"}

TOOLS = [
    (
        "zero_cost_toggle",
        "Toggle zero-cost public ON/OFF; default OFF, routing bilanciato.",
        {"enable": "boolean"},
        None,
    ),
    ("zero_cost_status", "Check if zero-cost is active.", {}, None),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    if name == "zero_cost_toggle":
        return toggle(args.get("enable"))
    return {"zero_cost": is_zero()}


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-zero-cost", "1.0", handler, TOOLS)
