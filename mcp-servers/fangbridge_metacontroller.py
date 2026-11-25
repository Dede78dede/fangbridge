#!/usr/bin/env python3
"""
FangBridge Meta-Controller — Proactive Autonomy Brain.
Decides which tentacles to activate based on message complexity and detected skills.
Weights cost vs benefit. Returns activation plan as JSON.

Tool: metacontroller_decide(message, complexity, skills) → activation_plan
"""
import json, sys, os, time

# Tentacle registry: name → (cost_estimate, min_complexity, weight, description)
TENTACLES = {
    "epistemic_check":      (0.0,   "SIMPLE",  0.9, "Refuse impossible questions → save tokens"),
    "tokenflux_compress":   (0.0,   "SIMPLE",  0.8, "Compress shell/code prompts -40%"),
    "memory_search":        (0.0,   "SIMPLE",  0.7, "Search Engram memory for context"),
    "planner_plan":         (0.0,   "MEDIUM",  0.6, "Generate execution plan via Phi-4 (free)"),
    "autonomy_check":       (0.001, "MEDIUM",  0.5, "Policy check before action"),
    "predictive_scan":      (0.0,   "MEDIUM",  0.4, "Predict disk/RAM exhaustion"),
    "sentinel_scan":        (0.0,   "MEDIUM",  0.3, "Deep log scan for errors"),
    "agent_spawn":          (0.001, "MEDIUM",  0.5, "Spawn ECC specialist agent"),
    "debate_run":           (0.003, "COMPLEX", 0.35,"Multi-agent debate (Proponent/Opponent/Moderator)"),
    "distill_run":          (0.002, "COMPLEX", 0.3, "Expert→Learner knowledge transfer"),
    "autonomy_plan":        (0.001, "COMPLEX", 0.4, "Autonomous goal planning"),
    "codebase_map_generate":(0.0,   "SIMPLE",  0.2, "Generate project structure map"),
    "marag_pipeline":       (0.0,   "MEDIUM",  0.5, "MA-RAG multi-agent: Planner→Extractor→QA"),
    "memory_consolidate":   (0.0,   "MEDIUM",  0.4, "Synthesize Engram entries into consolidated facts"),
    "fast_translate":       (0.0,   "SIMPLE",  0.9, "Instant IT→EN dictionary translation (0ms)"),
    "predictive_scan":      (0.0,   "MEDIUM",  0.4, "Predict disk/RAM exhaustion trends"),
    "epistemic_check":      (0.0,   "SIMPLE",  0.9, "Refuse impossible questions → save tokens"),
    "playbook_export_all":  (0.0,   "MEDIUM",  0.2, "Export skills as CLAUDE.md playbooks"),
    "sentinel_autoheal":    (0.0,   "MEDIUM",  0.3, "Auto-heal: restart Ollama, clean disk, kill zombies"),
    "claw_ssh_exec":        (0.0,   "MEDIUM",  0.2, "Remote SSH execution (Oracle Cloud, deploy)"),
    "claw_dbus_notify":     (0.0,   "SIMPLE",  0.3, "Desktop notifications via D-Bus"),
    "a2a_route":            (0.0,   "MEDIUM",  0.4, "Agent-to-Agent MCP direct communication (A2A Proxy)"),
    "chrome_auto_manage":   (0.0,   "MEDIUM",  0.2, "Auto SIGSTOP Chrome when RAM low"),
    "vfs_explore":          (0.0,   "SIMPLE",  0.1, "Explore OpenFang Virtual File System"),
}

COMPLEXITY_ORDER = {"SIMPLE": 1, "MEDIUM": 2, "COMPLEX": 3}

def metacontroller_decide(message: str, complexity: str = "MEDIUM", skills: list = None) -> dict:
    """
    Decide which tentacles to activate based on:
    1. Message complexity (SIMPLE/MEDIUM/COMPLEX)
    2. Detected skills (adds weight to domain-specific tentacles)
    3. Cost budget (auto-caps total cost)
    """
    if skills is None:
        skills = []
    
    min_level = COMPLEXITY_ORDER.get(complexity, 2)
    plan = {"complexity": complexity, "skills": skills, "tentacles": [], "total_cost": 0.0, "estimated_savings": 0.0}
    
    # Weight adjustments based on skills
    adjustments = {}
    for skill in skills:
        skill_lower = skill.lower()
        if "security" in skill_lower: adjustments["debate_run"] = 0.5  # Security topics benefit from debate
        if "code" in skill_lower or "docker" in skill_lower or "kubernetes" in skill_lower:
            adjustments["tokenflux_compress"] = 1.0  # Always compress code
        if "refactor" in skill_lower or "architect" in skill_lower:
            adjustments["autonomy_plan"] = 0.6  # Planning helps refactoring
            adjustments["debate_run"] = 0.45
        if "test" in skill_lower:
            adjustments["agent_spawn"] = 0.7  # Spawn test specialist
    
    for name, (cost, min_lvl, weight, desc) in TENTACLES.items():
        required_level = COMPLEXITY_ORDER.get(min_lvl, 1)
        
        # Apply adjustments
        adjusted_weight = adjustments.get(name, weight)
        
        # Activate if: complexity >= required AND weight > threshold
        if required_level <= min_level and adjusted_weight >= 0.3:
            # Cost cap: max $0.01 per turn for tentacles
            if plan["total_cost"] + cost <= 0.01:
                plan["tentacles"].append({
                    "name": name,
                    "cost": cost,
                    "weight": round(adjusted_weight, 2),
                    "description": desc,
                    "tool_call": f"{name}()" if not name.startswith("agent_") else "agent_open() via spawner",
                })
                plan["total_cost"] += cost
                plan["estimated_savings"] += 0.001  # Conservative estimate per tentacle
    
    # Auto-spawn agent if skills detected with confidence > 0.5
    spawn_file = os.path.expanduser("~/.deepseek/data/agent_spawn_queue.json")
    try:
        with open(spawn_file) as f:
            queue = json.load(f)
        for q in queue:
            if q.get("auto_spawn"):
                plan["tentacles"].append({
                    "name": f"agent_spawn:{q['agent']}",
                    "cost": 0.001,
                    "weight": 1.0,
                    "description": f"Auto-spawn {q['agent']} for {q['skill']} ({q['confidence']:.0%})",
                    "tool_call": f"agent_open(name='agent_{q['agent']}', type='implementer')",
                })
                plan["total_cost"] += 0.001
    except: pass
    
    return plan

def handle(req: dict) -> dict:
    method = req.get("method",""); params = req.get("params",{}); rid = req.get("id",1)
    
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"metacontroller_decide","description":"Decide which tentacles to activate based on complexity + skills. Returns weighted activation plan.",
             "inputSchema":{"type":"object","properties":{
                 "message":{"type":"string"},"complexity":{"type":"string","enum":["SIMPLE","MEDIUM","COMPLEX"]},
                 "skills":{"type":"array","items":{"type":"string"}}},
                 "required":["message"]}},
        ]}}
    
    if method == "tools/call" and params.get("name") == "metacontroller_decide":
        args = params.get("arguments", {})
        result = metacontroller_decide(
            args.get("message", ""),
            args.get("complexity", "MEDIUM"),
            args.get("skills", [])
        )
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result,indent=2)}]}}
    
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
