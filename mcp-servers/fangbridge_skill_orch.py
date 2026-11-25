#!/usr/bin/env python3
"""
FangBridge Skill Orchestrator — Coordinatore skill autonome.
Risolve conflitti, calcola priorità, produce piani di integrazione
per Hands/Engram/Claw. Il LLM esegue i passi restituiti.

Tool:
  skill_conflict_check(name_a, name_b)  — verifica conflitti tra due skill
  skill_integrate(name, targets)        — piano integrazione Hands/Engram/Claw
  skill_priority_list()                 — lista skill ordinate per priorità
  skill_orch_status()                   — stato completo orchestrator
"""
import json, sys, os
from datetime import datetime
from pathlib import Path

BASE = os.path.expanduser("~/.deepseek")
REGISTRY_PATH = os.path.join(BASE, "data", "skill_registry.json")
TRACKER_PATH = os.path.join(BASE, "data", "skill_tracker.json")
MCP_PATH = os.path.join(BASE, "mcp.json")

def _load_registry() -> dict:
    if os.path.exists(REGISTRY_PATH):
        with open(REGISTRY_PATH) as f:
            return json.load(f)
    return {"skills": {}}

def _load_tracker() -> dict:
    if os.path.exists(TRACKER_PATH):
        with open(TRACKER_PATH) as f:
            return json.load(f)
    return {"loaded_skills": {}, "stats": {}}

def _mcp_available(server_name: str) -> bool:
    if not os.path.exists(MCP_PATH):
        return False
    try:
        with open(MCP_PATH) as f:
            mcp = json.load(f)
        servers = mcp.get("servers", {})
        srv = servers.get(server_name, {})
        return srv.get("enabled", False) and not srv.get("disabled", True)
    except:
        return False

def skill_conflict_check(name_a: str, name_b: str) -> dict:
    reg = _load_registry()
    skills = reg.get("skills", {})
    skill_a = skills.get(name_a)
    skill_b = skills.get(name_b)
    if not skill_a:
        return {"error": f"Skill '{name_a}' not found"}
    if not skill_b:
        return {"error": f"Skill '{name_b}' not found"}

    declared = name_b in skill_a.get("conflicts_with", [])
    mcp_a = set(skill_a.get("mcp_servers", []))
    mcp_b = set(skill_b.get("mcp_servers", []))
    shared_mcp = list(mcp_a & mcp_b)
    tools_a = set(skill_a.get("tools_used", []))
    tools_b = set(skill_b.get("tools_used", []))
    shared_tools = list(tools_a & tools_b)

    if declared or shared_mcp:
        severity = "high"
        winner = name_a if skill_a["priority"] >= skill_b["priority"] else name_b
        recommendation = f"Use only one. Prefer '{winner}' (higher priority)."
    elif shared_tools:
        severity = "medium"
        recommendation = f"Shared tools: {shared_tools}. Can coexist sequentially."
    else:
        severity = "none"
        recommendation = "No conflicts. Can coexist."

    return {
        "skill_a": name_a, "skill_b": name_b,
        "conflict": declared or bool(shared_mcp) or bool(shared_tools),
        "severity": severity,
        "declared_conflict": declared,
        "shared_mcp_servers": shared_mcp,
        "shared_tools": shared_tools,
        "recommendation": recommendation
    }

def skill_integrate(name: str, targets: list = None) -> dict:
    reg = _load_registry()
    skills = reg.get("skills", {})
    skill = skills.get(name)
    if not skill:
        return {"error": f"Skill '{name}' not found"}

    if targets is None:
        targets = ["hands", "engram", "claw"]

    plan = {
        "skill": name,
        "priority": skill.get("priority", 5),
        "hands_capable": skill.get("hands_capable", False),
        "engram_context": skill.get("engram_context", ""),
        "steps": [],
        "available_mcp": {}
    }

    if "hands" in targets:
        hands_ok = _mcp_available("fangbridge-hands-proactive")
        plan["available_mcp"]["hands"] = hands_ok
        if hands_ok and skill.get("hands_capable"):
            plan["steps"].append({
                "target": "hands",
                "action": "health_pulse",
                "tool": "fangbridge-hands-proactive:health_pulse",
                "reason": f"Verify env for {name}",
                "priority": "optional"
            })

    if "engram" in targets:
        engram_ok = _mcp_available("Engram")
        plan["available_mcp"]["engram"] = engram_ok
        if engram_ok and skill.get("engram_context"):
            plan["steps"].append({
                "target": "engram",
                "action": "mem_save",
                "tool": "Engram:mem_save",
                "content": f"Skill '{name}' activated — {skill.get('engram_context')}",
                "collection": "skill_context",
                "reason": "Save skill context",
                "priority": "recommended"
            })

    if "claw" in targets:
        plan["available_mcp"]["claw"] = {"dbus": False, "ssh": False}
        if name in ("documents", "presentations", "pdf", "spreadsheets"):
            plan["steps"].append({
                "target": "claw",
                "action": "desktop_preview",
                "tool": "claw:open",
                "reason": f"Preview {name} output with desktop app",
                "priority": "optional"
            })

    if not plan["steps"]:
        plan["steps"].append({
            "target": "none",
            "action": "no_integration",
            "reason": f"Skill '{name}' has no integration requirements"
        })

    return plan

def skill_priority_list() -> dict:
    reg = _load_registry()
    skills = reg.get("skills", {})
    sorted_skills = sorted(skills.items(), key=lambda x: (x[1].get("priority", 0), x[0]), reverse=True)
    return {
        "skills": [{
            "name": name,
            "priority": info.get("priority", 0),
            "token_cost": info.get("token_cost_approx", 0),
            "hands_capable": info.get("hands_capable", False),
            "contextual": info.get("contextual", False),
            "triggers_sample": info.get("triggers", [])[:5]
        } for name, info in sorted_skills],
        "total": len(sorted_skills)
    }

def skill_orch_status() -> dict:
    reg = _load_registry()
    tracker = _load_tracker()
    active = {k: v for k, v in tracker.get("loaded_skills", {}).items() if v.get("status") == "active"}
    mcp_status = {
        "hands": _mcp_available("fangbridge-hands-proactive"),
        "engram": _mcp_available("Engram"),
        "skill_tracker": _mcp_available("fangbridge-skill-tracker"),
        "skill_detector": os.path.exists(os.path.join(BASE, "mcp-servers", "fangbridge_skill_detector.py")),
    }
    return {
        "orchestrator": "v1.0",
        "registry": {"total_skills": len(reg.get("skills", {})), "generated_at": reg.get("generated_at", "unknown")},
        "tracker": {"active_skills": list(active.keys()), "stats": tracker.get("stats", {})},
        "mcp_integration": mcp_status,
    }

# ═══ MCP Interface ═══════════════════════════════════════

def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "skill_conflict_check", "description": "Check if two skills conflict (shared tools, MCP servers, or declared conflicts). Returns severity and recommendation.",
             "inputSchema": {"type": "object", "properties": {"name_a": {"type": "string"}, "name_b": {"type": "string"}}, "required": ["name_a", "name_b"]}},
            {"name": "skill_integrate", "description": "Generate integration plan for a skill with Hands/Engram/Claw. Returns steps for the LLM to execute.",
             "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}, "targets": {"type": "array", "items": {"type": "string", "enum": ["hands", "engram", "claw"]}}}, "required": ["name"]}},
            {"name": "skill_priority_list", "description": "List all skills ordered by priority (highest first).",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "skill_orch_status", "description": "Overall orchestrator status: registry, tracker, MCP availability.",
             "inputSchema": {"type": "object", "properties": {}}},
        ]}}

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        if name == "skill_conflict_check":
            result = skill_conflict_check(args.get("name_a", ""), args.get("name_b", ""))
        elif name == "skill_integrate":
            result = skill_integrate(args.get("name", ""), args.get("targets", None))
        elif name == "skill_priority_list":
            result = skill_priority_list()
        elif name == "skill_orch_status":
            result = skill_orch_status()
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
        return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}}

    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown method: {method}"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
