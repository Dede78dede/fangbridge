#!/usr/bin/env python3
"""FangBridge Ollama Functions — Registra tool MCP come funzioni Ollama. MCP #118."""

import json
import os

FUNCTIONS_FILE = os.path.expanduser("~/.deepseek/data/ollama_functions.json")

FUNCTIONS = [
    {
        "name": "fang_memory_search",
        "description": "Search FangBridge memory for relevant context",
        "parameters": {"query": "string"},
    },
    {
        "name": "fang_skill_detect",
        "description": "Detect relevant ECC skills for a task",
        "parameters": {"prompt": "string"},
    },
    {
        "name": "fang_web_search",
        "description": "Search the web via DuckDuckGo (free, no API key)",
        "parameters": {"query": "string"},
    },
    {
        "name": "fang_math_eval",
        "description": "Evaluate math expressions deterministically via qalc",
        "parameters": {"expression": "string"},
    },
    {
        "name": "fang_doc_convert",
        "description": "Convert documents to markdown via markitdown/pandoc",
        "parameters": {"filepath": "string"},
    },
    {
        "name": "fang_health_check",
        "description": "Check system health: RAM, Ollama, services, network",
        "parameters": {},
    },
    {
        "name": "fang_agent_spawn",
        "description": "Spawn an ECC specialist agent for a task",
        "parameters": {"skill": "string", "prompt": "string"},
    },
    {
        "name": "fang_chromadb_query",
        "description": "Query vector memory (ChromaDB) for context",
        "parameters": {"query": "string"},
    },
    {
        "name": "fang_gateway_call",
        "description": "Call an LLM through the FangBridge gateway (15 providers)",
        "parameters": {"prompt": "string"},
    },
    {
        "name": "fang_apt_install",
        "description": "Install Ubuntu packages autonomously",
        "parameters": {"packages": "string"},
    },
]


def register():
    with open(FUNCTIONS_FILE, "w") as f:
        json.dump({"functions": FUNCTIONS, "total": len(FUNCTIONS)}, f, indent=2)
    return {"registered": len(FUNCTIONS), "file": FUNCTIONS_FILE}


def handle(req):
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "ollama_functions_register",
                        "description": "Register FangBridge MCP tools as Ollama functions for function calling.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "ollama_functions_list",
                        "description": "List registered Ollama functions.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }
    if m == "tools/call":
        t = p.get("name", "")
        if t == "ollama_functions_register":
            r = register()
        elif t == "ollama_functions_list":
            try:
                with open(FUNCTIONS_FILE) as f:
                    r = json.load(f)
            except Exception:
                r = {"error": "not registered yet"}
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {"content": [{"type": "text", "text": json.dumps(r, indent=2)}]},
        }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
