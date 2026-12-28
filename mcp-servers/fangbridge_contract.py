#!/usr/bin/env python3
"""FangBridge Contract Validation Layer — validates payloads between Python, Engram, and OpenFang.
Uses JSON Schema to ensure type safety across all service boundaries.
Similar to ABJ (API Blueprint JSON) but integrated into FangBridge MCP pipeline."""

import json

# ─── Contract Definitions ───
MEMORY_STORE_SCHEMA = {
    "type": "object",
    "required": ["content"],
    "properties": {
        "content": {"type": "string", "minLength": 1},
        "collection": {
            "type": "string",
            "enum": ["observation", "fact", "scenario", "user_profile"],
        },
        "tags": {"type": "array", "items": {"type": "string"}},
    },
}

AGENT_EXECUTION_SCHEMA = {
    "type": "object",
    "required": ["hand_type", "input"],
    "properties": {
        "task_id": {"type": "string", "pattern": "^[a-f0-9-]+$"},
        "hand_type": {
            "type": "string",
            "enum": ["ResearchHand", "CodeHand", "ShellHand", "MemoryHand"],
        },
        "input": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "context_ids": {"type": "array", "items": {"type": "string"}},
            },
        },
        "output_schema": {"type": "object"},
    },
}

ENGRAM_SAVE_SCHEMA = {
    "type": "object",
    "required": ["title", "content"],
    "properties": {
        "title": {"type": "string", "minLength": 1, "maxLength": 200},
        "content": {"type": "string", "minLength": 1, "maxLength": 10000},
        "type": {
            "type": "string",
            "enum": ["observation", "decision", "session_summary", "system_config"],
        },
        "scope": {"type": "string", "enum": ["project", "global"]},
    },
}

OPENFANG_FILE_SCHEMA = {
    "type": "object",
    "required": ["path"],
    "properties": {
        "path": {"type": "string", "minLength": 1},
        "content": {"type": "string"},
    },
}

SCHEMAS = {
    "memory_store": MEMORY_STORE_SCHEMA,
    "agent_execution": AGENT_EXECUTION_SCHEMA,
    "engram_save": ENGRAM_SAVE_SCHEMA,
    "openfang_file": OPENFANG_FILE_SCHEMA,
}


def validate_quick(data: dict, schema: dict) -> tuple[bool, str]:
    """Fast validation without importing jsonschema. Checks required fields and types."""
    if not isinstance(data, dict):
        return False, "must be an object"

    for field in schema.get("required", []):
        if field not in data:
            return False, f"missing required field: {field}"

    for field, prop in schema.get("properties", {}).items():
        if field in data:
            ptype = prop.get("type", "")
            if ptype == "string" and not isinstance(data[field], str):
                return (
                    False,
                    f"{field}: expected string, got {type(data[field]).__name__}",
                )
            if ptype == "array" and not isinstance(data[field], list):
                return False, f"{field}: expected array"
            if ptype == "object" and not isinstance(data[field], dict):
                return False, f"{field}: expected object"

    return True, "valid"


def validate_payload(payload_type: str, data: dict) -> dict:
    """Validate a payload against its contract. Returns {valid: bool, error: str}."""
    schema = SCHEMAS.get(payload_type)
    if not schema:
        return {"valid": False, "error": f"unknown payload type: {payload_type}"}

    valid, msg = validate_quick(data, schema)
    return {"valid": valid, "error": msg if not valid else "", "type": payload_type}


# ═══ SHELL COMMAND WHITELIST ═══
SHELL_WHITELIST = {
    "safe": [
        "ls",
        "cat",
        "head",
        "tail",
        "grep",
        "find",
        "which",
        "echo",
        "date",
        "uptime",
        "free",
        "df",
        "du",
        "ps",
        "top",
        "htop",
        "pstree",
        "systemctl --user status",
        "systemctl --user list",
        "journalctl --user -n",
        "ping -c",
        "curl -s",
        "wget -q",
        "git status",
        "git log",
        "git diff",
        "git branch",
        "python3 --version",
        "python3 -c",
        "pip3 list",
        "pip3 show",
        "ollama list",
        "ollama ps",
        "python3 ~/.deepseek/mcp-servers/",
    ],
    "restricted": [
        "rm ",
        "mv ",
        "cp ",
        "chmod ",
        "chown ",
        "kill ",
        "pkill ",
        "systemctl restart",
        "systemctl stop",
        "systemctl start",
        "pip3 install",
        "pip3 uninstall",
        "apt ",
        "snap ",
    ],
}


def validate_command(command: str) -> dict:
    """Check if a shell command is in the whitelist."""
    # Check restricted first
    for restricted in SHELL_WHITELIST.get("restricted", []):
        if restricted in command:
            return {
                "valid": False,
                "reason": f"Restricted command: '{restricted}'. Requires confirmation.",
                "restricted": True,
            }

    # Check safe commands
    for allowed in SHELL_WHITELIST.get("safe", []):
        if command.strip().startswith(allowed) or allowed in command:
            return {
                "valid": True,
                "reason": f"Allowed: '{allowed}'",
                "restricted": False,
            }

    # Unknown command
    return {
        "valid": False,
        "reason": f"Command not in whitelist: '{command[:60]}'. Submit for approval.",
        "restricted": True,
    }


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
                        "name": "validate_payload",
                        "description": "Validate a payload (memory_store, agent_execution, engram_save, openfang_file) against JSON Schema contract.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "payload_type": {"type": "string"},
                                "data": {"type": "object"},
                            },
                            "required": ["payload_type", "data"],
                        },
                    },
                    {
                        "name": "list_contracts",
                        "description": "List all available payload contracts.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "validate_command",
                        "description": "Check if a shell command is in the security whitelist. Returns valid/restricted/rejected.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"command": {"type": "string"}},
                            "required": ["command"],
                        },
                    },
                ]
            },
        }
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        if name == "validate_payload":
            result = validate_payload(args["payload_type"], args["data"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
            }
        if name == "list_contracts":
            contracts = {k: list(v.get("required", [])) for k, v in SCHEMAS.items()}
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(contracts)}]
                },
            }
        if name == "validate_command":
            result = validate_command(args.get("command", ""))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
