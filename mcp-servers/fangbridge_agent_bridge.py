#!/usr/bin/env python3
"""
FangBridge Agent Bridge — Maps detected skills to ECC specialist agents.
When the detector activates a skill, this bridge finds the best ECC agent
and generates the agent_open call for parallel execution.

Tool:
  agent_for_skill(skill_name) → agent_open parameters
  agent_list() → all available ECC agents with descriptions
"""
import json, sys, os, re

AGENTS_DIR = os.path.expanduser("~/workspace/ECC/agents")

# Auto-generated mapping: skill domain → best ECC agent
SKILL_AGENT_MAP = {
    "security": "security-reviewer",
    "code-review": "code-reviewer",
    "architect": "architect",
    "testing": "tdd-guide",
    "react": "react-build-resolver",
    "python": "python-reviewer",
    "rust": "rust-reviewer",
    "database": "database-reviewer",
    "network": "network-architect",
    "docker": "build-error-resolver",
    "kubernetes": "network-architect",
    "api": "fastapi-reviewer",
    "performance": "performance-optimizer",
    "debugging": "silent-failure-hunter",
    "accessibility": "harness-optimizer",
    "document": "doc-updater",
    "documents": "doc-updater",
    "documentation": "doc-updater",
    "spreadsheets": "doc-updater",
    "presentations": "doc-updater",
    "pdf": "doc-updater",
    "refactor": "code-simplifier",
    "mobile": "flutter-reviewer",
    "kotlin": "kotlin-reviewer",
    "java": "java-build-resolver",
    "cpp": "cpp-reviewer",
    "csharp": "csharp-reviewer",
    "golang": "go-build-resolver",
    "typescript": "typescript-reviewer",
    "php": "php-reviewer",
    "dart": "dart-build-resolver",
    "e2e": "e2e-runner",
    "planning": "planner",
    "explore": "code-explorer",
}

def _load_agent(name: str) -> dict:
    """Load agent frontmatter from .md file."""
    agent_file = os.path.join(AGENTS_DIR, f"{name}.md")
    if not os.path.exists(agent_file):
        return {}
    with open(agent_file) as f:
        content = f.read()
    # Parse YAML frontmatter
    if not content.startswith("---"):
        return {}
    end = content.find("---", 3)
    if end == -1:
        return {}
    fm = {}
    for line in content[3:end].strip().split("\n"):
        if ":" in line:
            k, _, v = line.partition(":")
            fm[k.strip()] = v.strip()
    return fm

def _find_agent_by_keyword(keyword: str) -> str:
    """Find agent by matching in name/description."""
    if not os.path.exists(AGENTS_DIR):
        return None
    keyword_lower = keyword.lower()
    for fname in sorted(os.listdir(AGENTS_DIR)):
        if not fname.endswith(".md"):
            continue
        agent_name = fname[:-3]
        agent_info = _load_agent(agent_name)
        desc = agent_info.get("description", "").lower()
        if keyword_lower in agent_name.lower() or keyword_lower in desc:
            return agent_name
    return None

def agent_for_skill(skill_name: str) -> dict:
    """Find the best ECC agent for a detected skill."""
    # 1. Direct map lookup by skill name
    for domain, agent in SKILL_AGENT_MAP.items():
        if domain in skill_name.lower():
            return {"skill": skill_name, "agent": agent, "source": "map", 
                    "agent_open": {"name": f"agent_{agent}", "type": "implementer", 
                                   "model": "deepseek-v4-flash", 
                                   "prompt": f"Execute {skill_name} task using your specialist knowledge."}}
    
    # 2. Keyword search in agent names/descriptions
    parts = skill_name.replace("-", " ").split()
    for part in parts:
        if len(part) > 2:
            agent = _find_agent_by_keyword(part)
            if agent:
                return {"skill": skill_name, "agent": agent, "source": "keyword",
                        "agent_open": {"name": f"agent_{agent}", "type": "explore",
                                       "model": "deepseek-v4-flash",
                                       "prompt": f"Execute {skill_name} task using your specialist knowledge."}}
    
    # 3. Default: code-explorer for generic tasks
    return {"skill": skill_name, "agent": "code-explorer", "source": "default",
            "agent_open": {"name": f"agent_code-explorer", "type": "explore",
                           "model": "deepseek-v4-flash",
                           "prompt": f"Execute {skill_name} task."}}

def agent_list() -> dict:
    """List all available ECC agents."""
    if not os.path.exists(AGENTS_DIR):
        return {"error": "ECC agents directory not found", "agents": []}
    
    agents = []
    for fname in sorted(os.listdir(AGENTS_DIR)):
        if not fname.endswith(".md"):
            continue
        agent_name = fname[:-3]
        info = _load_agent(agent_name)
        agents.append({
            "name": agent_name,
            "description": info.get("description", "")[:120],
            "model": info.get("model", "sonnet"),
        })
    
    return {"total": len(agents), "agents": agents}

def handle(req: dict) -> dict:
    method = req.get("method", ""); params = req.get("params", {}); rid = req.get("id", 1)
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"agent_for_skill","description":"Find best ECC agent for a detected skill. Returns agent_open parameters.",
             "inputSchema":{"type":"object","properties":{"skill_name":{"type":"string"}},"required":["skill_name"]}},
            {"name":"agent_list","description":"List all 64 ECC specialist agents with descriptions.",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}
    if method == "tools/call":
        name = params.get("name",""); args = params.get("arguments",{})
        result = agent_for_skill(args["skill_name"]) if name == "agent_for_skill" else agent_list() if name == "agent_list" else None
        if result: return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
