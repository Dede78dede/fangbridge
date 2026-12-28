#!/usr/bin/env python3
"""
FangBridge Skill Tracker — MCP server per tracciamento skill caricate/scaricate.
Registra load, mark_used, unload_used. Persiste in ~/.deepseek/data/skill_tracker.json.
Le skill vengono scaricate SUBITO dopo il turno in cui sono state usate.
"""

import json
import os
from datetime import datetime

BASE = os.path.expanduser("~/.deepseek")
DATA = os.path.join(BASE, "data")
TRACKER_FILE = os.path.join(DATA, "skill_tracker.json")

os.makedirs(DATA, exist_ok=True)


def _load_tracker() -> dict:
    if os.path.exists(TRACKER_FILE):
        try:
            with open(TRACKER_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "loaded_skills": {},
        "history": [],
        "stats": {"total_loads": 0, "total_unloads": 0, "tokens_saved": 0},
    }


def _save_tracker(data: dict):
    with open(TRACKER_FILE, "w") as f:
        json.dump(data, f, indent=2)


def skill_tracker_load(name: str, token_cost: int = 0) -> dict:
    """Register a skill as loaded into context."""
    data = _load_tracker()
    now = datetime.now().isoformat()

    if (
        name in data["loaded_skills"]
        and data["loaded_skills"][name].get("status") == "active"
    ):
        return {"status": "already_loaded", "skill": name}

    data["loaded_skills"][name] = {
        "loaded_at_time": now,
        "loaded_at_turn": data["stats"]["total_loads"] + 1,
        "token_cost": token_cost,
        "status": "active",
        "used_in_current_turn": False,
    }
    data["stats"]["total_loads"] += 1
    data["history"].append({"action": "load", "skill": name, "time": now})

    if len(data["history"]) > 200:
        data["history"] = data["history"][-200:]

    _save_tracker(data)
    return {"status": "loaded", "skill": name, "token_cost": token_cost}


def skill_tracker_mark_used(name: str) -> dict:
    """Mark a skill as used in the current turn — triggers auto-unload at turn end."""
    data = _load_tracker()

    if name not in data["loaded_skills"]:
        return {
            "status": "not_loaded",
            "skill": name,
            "hint": "Call skill_tracker_load first",
        }

    data["loaded_skills"][name]["used_in_current_turn"] = True
    _save_tracker(data)
    return {"status": "marked_used", "skill": name}


def skill_tracker_unload_used() -> dict:
    """Unload all used skills IMMEDIATELY. Called by post-turn hook after every turn."""
    data = _load_tracker()
    unloaded = []
    tokens_freed = 0

    for name, info in list(data["loaded_skills"].items()):
        if info.get("used_in_current_turn") and info.get("status") == "active":
            info["status"] = "unloaded"
            info["unloaded_at_time"] = datetime.now().isoformat()
            tokens_freed += info.get("token_cost", 0)
            unloaded.append(name)
            data["history"].append(
                {
                    "action": "unload",
                    "skill": name,
                    "time": datetime.now().isoformat(),
                    "tokens_freed": info.get("token_cost", 0),
                }
            )

    # Safety net: unload any stale active skills (loaded but never marked used)
    for name, info in list(data["loaded_skills"].items()):
        if info.get("status") == "active" and not info.get("used_in_current_turn"):
            info["status"] = "unloaded"
            info["unloaded_at_time"] = datetime.now().isoformat()
            info["unload_reason"] = "stale"
            unloaded.append(name)
            data["history"].append(
                {
                    "action": "unload_stale",
                    "skill": name,
                    "time": datetime.now().isoformat(),
                }
            )

    data["stats"]["total_unloads"] += len(unloaded)
    data["stats"]["tokens_saved"] += tokens_freed

    # Keep only active skills in the registry
    active = {
        k: v for k, v in data["loaded_skills"].items() if v.get("status") == "active"
    }
    data["loaded_skills"] = active

    _save_tracker(data)

    return {
        "unloaded": unloaded,
        "count": len(unloaded),
        "tokens_freed": tokens_freed,
        "total_saved": data["stats"]["tokens_saved"],
        "still_active": list(active.keys()),
    }


def skill_tracker_status() -> dict:
    """Return current tracker state."""
    data = _load_tracker()
    active = {
        k: v for k, v in data["loaded_skills"].items() if v.get("status") == "active"
    }
    return {
        "active_skills": list(active.keys()),
        "active_details": active,
        "stats": data["stats"],
        "recent_history": data["history"][-10:],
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
                        "name": "skill_tracker_load",
                        "description": "Register a skill as loaded into context. Call after load_skill().",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "name": {
                                    "type": "string",
                                    "description": "Skill name (e.g. 'documents', 'pdf')",
                                },
                                "token_cost": {
                                    "type": "integer",
                                    "description": "Approximate token cost of the skill (default 0)",
                                },
                            },
                            "required": ["name"],
                        },
                    },
                    {
                        "name": "skill_tracker_mark_used",
                        "description": "Mark a loaded skill as used in the current turn. Triggers auto-unload at turn end.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string", "description": "Skill name"}
                            },
                            "required": ["name"],
                        },
                    },
                    {
                        "name": "skill_tracker_unload_used",
                        "description": "Unload all skills marked as used. Called automatically by post-turn hook.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "skill_tracker_status",
                        "description": "Show current skill tracker state: active skills, stats, recent history.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})

        if name == "skill_tracker_load":
            result = skill_tracker_load(args.get("name", ""), args.get("token_cost", 0))
        elif name == "skill_tracker_mark_used":
            result = skill_tracker_mark_used(args.get("name", ""))
        elif name == "skill_tracker_unload_used":
            result = skill_tracker_unload_used()
        elif name == "skill_tracker_status":
            result = skill_tracker_status()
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
