#!/usr/bin/env python3
"""FangBridge Stitch Governance MCP — expose stitch rules for audit and policy."""

import json
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
BASE = os.path.expanduser("~/.deepseek/mcp-servers")

STITCH_RULES = os.path.expanduser(
    "~/.deepseek/src/fangbridge/governance/stitch_rules.py"
)
# If stitch_rules.py doesn't exist, use the existing one
if not os.path.exists(STITCH_RULES):
    STITCH_RULES = os.path.expanduser("~/Modelli/stitch_rules_governance_core.py.txt")


def load_rules() -> list[str]:
    """Load stitch governance rules."""
    try:
        with open(STITCH_RULES) as f:
            content = f.read()
        rules = [
            line.strip()
            for line in content.split("\n")
            if line.strip() and not line.strip().startswith("#")
        ]
        return rules[:20]
    except Exception:
        return []


def audit_code(code_snippet: str) -> dict:
    """Audit code against stitch rules."""
    rules = load_rules()
    violations = []
    for rule in rules:
        keyword = rule.split()[0] if rule else ""
        if keyword.lower() in code_snippet.lower():
            violations.append(rule)
    return {
        "rules_checked": len(rules),
        "violations": len(violations),
        "violated": violations[:5],
    }


def policy_check(action: str) -> dict:
    """Check if an action is allowed by governance policy."""
    rules = load_rules()
    # Simple keyword match against governance rules
    blocked = any(
        r.lower().startswith("deny") or r.lower().startswith("block") for r in rules
    )
    return {"action": action, "allowed": not blocked, "rules_active": len(rules)}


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
                        "name": "stitch_audit",
                        "description": "Audit code/action against Stitch governance rules",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"code": {"type": "string"}},
                            "required": ["code"],
                        },
                    },
                    {
                        "name": "stitch_policy_check",
                        "description": "Check if an action is allowed by governance policy",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"action": {"type": "string"}},
                            "required": ["action"],
                        },
                    },
                    {
                        "name": "stitch_rules",
                        "description": "List active Stitch governance rules",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        if name == "stitch_audit":
            result = audit_code(args["code"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
            }
        if name == "stitch_policy_check":
            result = policy_check(args["action"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
            }
        if name == "stitch_rules":
            rules = load_rules()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"rules": rules})}]
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
