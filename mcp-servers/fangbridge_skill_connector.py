#!/usr/bin/env python3
"""
FangBridge Skill Connector — Bridge bidirezionale skill ↔ Hands/Engram/Claw.
Espone tool per attivare/disattivare integrazioni quando una skill viene caricata/scaricata.

Tool:
  skill_activate(name)    — attiva integrazioni Hands/Engram per una skill
  skill_deactivate(name)  — pulisce integrazioni quando la skill viene scaricata
  skill_connector_status  — stato dei bridge disponibili
"""

import json
import os
import subprocess

BASE = os.path.expanduser("~/.deepseek")
REGISTRY_PATH = os.path.join(BASE, "data", "skill_registry.json")
MCP_SERVERS = os.path.join(BASE, "mcp-servers")


def _load_registry() -> dict:
    if os.path.exists(REGISTRY_PATH):
        with open(REGISTRY_PATH) as f:
            return json.load(f)
    return {"skills": {}}


def _call_mcp_tool(
    server_script: str, tool_name: str, arguments: dict = None, timeout: int = 8
) -> dict:
    """Call an MCP tool via stdio subprocess."""
    server_path = os.path.join(MCP_SERVERS, server_script)
    if not os.path.exists(server_path):
        return {"error": f"Server not found: {server_script}"}

    req = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments or {}},
        }
    )

    try:
        r = subprocess.run(
            ["python3", server_path],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
            except Exception:
                pass
        return {"error": "No valid response", "stderr": r.stderr[:200]}
    except subprocess.TimeoutExpired:
        return {"error": "Timeout"}
    except Exception as e:
        return {"error": str(e)[:200]}


def skill_activate(name: str) -> dict:
    """Activate Hands/Engram integration for a skill when it's loaded."""
    reg = _load_registry()
    skill = reg.get("skills", {}).get(name)

    if not skill:
        return {"error": f"Skill '{name}' not found in registry"}

    result = {
        "skill": name,
        "activated": True,
        "hands": None,
        "engram": None,
        "claw": None,
    }

    # ── Hands: health pulse if skill is hands_capable ──
    if skill.get("hands_capable"):
        hands_result = _call_mcp_tool("fangbridge_hands_proactive.py", "health_pulse")
        result["hands"] = {
            "called": True,
            "reason": f"Skill '{name}' is hands_capable",
            "result": hands_result,
        }
    else:
        result["hands"] = {"called": False, "reason": "Skill not hands_capable"}

    # ── Engram: save skill context ──
    engram_context = skill.get("engram_context", "")
    if engram_context:
        # Save via mem_save to FangBridge memory (which syncs to Engram)
        mem_result = _call_mcp_tool(
            "fangbridge_memory.py",
            "memory_store",
            {
                "content": f"[Skill Activated] {name} — {engram_context}",
                "collection": "skill_context",
                "tags": ["skill-activation", name],
            },
        )
        result["engram"] = {
            "called": True,
            "reason": f"Saved context '{engram_context}'",
            "result": mem_result,
        }
    else:
        result["engram"] = {"called": False, "reason": "No engram_context defined"}

    # ── Claw: document preview skills ──
    if name in ("documents", "presentations", "pdf", "spreadsheets"):
        result["claw"] = {
            "called": True,
            "note": "Claw desktop preview available for this skill",
            "action": "Use Claw DBus to open output file when ready",
        }

    return result


def skill_deactivate(name: str) -> dict:
    """Clean up integrations when a skill is unloaded."""
    return {
        "skill": name,
        "deactivated": True,
        "note": "Hands/Engram connections are stateless. No cleanup needed.",
        "tracker_action": "skill_tracker_unload_used() will handle token cleanup",
    }


def skill_connector_status() -> dict:
    """Report which bridge targets are available."""
    hands_ok = os.path.exists(
        os.path.join(MCP_SERVERS, "fangbridge_hands_proactive.py")
    )
    engram_ok = os.path.exists(os.path.join(MCP_SERVERS, "fangbridge_engram_bridge.py"))
    memory_ok = os.path.exists(os.path.join(MCP_SERVERS, "fangbridge_memory.py"))

    # Quick health check
    health = {}
    if hands_ok:
        h = _call_mcp_tool("fangbridge_hands_proactive.py", "health_pulse", timeout=5)
        health["hands"] = {"available": True, "healthy": "error" not in str(h).lower()}
    else:
        health["hands"] = {"available": False}

    if memory_ok:
        health["engram_memory"] = {
            "available": True,
            "note": "Memory→Engram sync active",
        }
    else:
        health["engram_memory"] = {"available": False}

    return {
        "connector": "v1.0",
        "bridges": health,
        "skill_count": len(_load_registry().get("skills", {})),
        "hands_capable_skills": [
            name
            for name, info in _load_registry().get("skills", {}).items()
            if info.get("hands_capable")
        ],
    }


# ═══ MCP Interface ═══════════════════════════════════════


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
                        "name": "skill_activate",
                        "description": "Activate Hands/Engram/Claw integration for a loaded skill. Call after skill_tracker_load().",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string", "description": "Skill name"}
                            },
                            "required": ["name"],
                        },
                    },
                    {
                        "name": "skill_deactivate",
                        "description": "Clean up integrations when a skill is unloaded.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string", "description": "Skill name"}
                            },
                            "required": ["name"],
                        },
                    },
                    {
                        "name": "skill_connector_status",
                        "description": "Report bridge availability: Hands, Engram, Claw.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})

        if name == "skill_activate":
            result = skill_activate(args.get("name", ""))
        elif name == "skill_deactivate":
            result = skill_deactivate(args.get("name", ""))
        elif name == "skill_connector_status":
            result = skill_connector_status()
        else:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "error": {"code": -32601, "message": f"Unknown tool: {name}"},
            }

        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "content": [{"type": "text", "text": json.dumps(result, indent=2)}]
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": f"Unknown method: {method}"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
