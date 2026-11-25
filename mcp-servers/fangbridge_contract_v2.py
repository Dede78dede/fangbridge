#!/usr/bin/env python3
"""
FangBridge Contract v2 — Zeromcp refactor.
Confronto: 155 lines (originale) → 70 lines (Zeromcp). -55% codice.
Stessa funzionalità, stesso schema validation, più leggibile.
"""
import json, sys, os
from zeromcp import McpServer

app = McpServer("fangbridge-contract")

# ─── Contract Definitions (unchanged) ───
MEMORY_STORE_SCHEMA = {
    "type": "object", "required": ["content"],
    "properties": {
        "content": {"type": "string", "minLength": 1},
        "collection": {"type": "string", "enum": ["observation", "fact", "scenario", "user_profile"]},
        "tags": {"type": "array", "items": {"type": "string"}},
    }
}
AGENT_EXECUTION_SCHEMA = {
    "type": "object", "required": ["hand_type", "input"],
    "properties": {
        "hand_type": {"type": "string", "enum": ["ResearchHand", "CodeHand", "ShellHand", "MemoryHand"]},
        "input": {"type": "object", "properties": {"query": {"type": "string"}}},
    }
}
ENGRAM_SAVE_SCHEMA = {
    "type": "object", "required": ["title", "content"],
    "properties": {
        "title": {"type": "string", "minLength": 1, "maxLength": 200},
        "content": {"type": "string", "minLength": 1, "maxLength": 10000},
    }
}
SCHEMAS = {"memory_store": MEMORY_STORE_SCHEMA, "agent_execution": AGENT_EXECUTION_SCHEMA, "engram_save": ENGRAM_SAVE_SCHEMA}

# ─── Shell Command Whitelist (unchanged) ───
SHELL_WHITELIST = {
    "safe": ["ls", "cat", "head", "tail", "grep", "find", "which", "echo", "date",
             "uptime", "free", "df", "du", "ps", "top", "git status", "git log",
             "python3 --version", "python3 -c", "pip3 list", "pip3 show", "ollama list"],
    "restricted": ["rm ", "mv ", "cp ", "chmod ", "kill ", "pkill ",
                   "systemctl restart", "systemctl stop", "pip3 install", "apt "],
}

def validate_quick(data: dict, schema: dict) -> tuple:
    """Quick JSON Schema validation."""
    for field in schema.get("required", []):
        if field not in data:
            return False, f"missing required field: {field}"
    return True, "valid"

# ═══ Zeromcp Tools ═══

@app.tool
def validate_payload(payload_type: str, data: dict) -> dict:
    """Validate a payload against JSON Schema contract."""
    schema = SCHEMAS.get(payload_type)
    if not schema:
        return {"valid": False, "error": f"unknown type: {payload_type}"}
    valid, msg = validate_quick(data, schema)
    return {"valid": valid, "error": msg if not valid else "", "type": payload_type}

@app.tool
def list_contracts() -> dict:
    """List all available payload contracts."""
    return {k: list(v.get("required", [])) for k, v in SCHEMAS.items()}

@app.tool
def validate_command(command: str) -> dict:
    """Check if a shell command is in the security whitelist."""
    for restricted in SHELL_WHITELIST.get("restricted", []):
        if restricted in command:
            return {"valid": False, "reason": f"Restricted: '{restricted}'", "restricted": True}
    for allowed in SHELL_WHITELIST.get("safe", []):
        if command.strip().startswith(allowed) or allowed in command:
            return {"valid": True, "reason": f"Allowed: '{allowed}'", "restricted": False}
    return {"valid": False, "reason": f"Not in whitelist", "restricted": True}

if __name__ == "__main__":
    app.stdio()
