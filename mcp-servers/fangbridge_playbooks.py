#!/usr/bin/env python3
"""FangBridge Playbooks — Skill → CLAUDE.md converter. Exports skills as Playbooks format."""
import json, sys, os

SKILLS_DIR = os.path.expanduser("~/.deepseek/skills")
PLAYBOOK_DIR = os.path.expanduser("~/.deepseek/data/playbooks")

def export_playbook(skill_name: str) -> dict:
    """Export a single skill as a CLAUDE.md playbook."""
    skill_md = os.path.join(SKILLS_DIR, skill_name, "SKILL.md")
    if not os.path.exists(skill_md):
        return {"error": f"Skill {skill_name} not found"}
    
    with open(skill_md) as f:
        content = f.read()
    
    # Extract frontmatter
    frontmatter = {}
    if content.startswith("---"):
        end = content.find("---", 3)
        if end > 0:
            for line in content[3:end].strip().split("\n"):
                if ":" in line:
                    k, v = line.split(":", 1)
                    frontmatter[k.strip()] = v.strip()
    
    playbook = {
        "name": skill_name,
        "title": frontmatter.get("name", skill_name),
        "description": frontmatter.get("description", ""),
        "source": f"skill:{skill_name}",
        "content": content,
        "size_chars": len(content),
    }
    
    # Save to playbooks dir
    os.makedirs(PLAYBOOK_DIR, exist_ok=True)
    pb_file = os.path.join(PLAYBOOK_DIR, f"{skill_name}.md")
    with open(pb_file, 'w') as f:
        f.write(content)
    
    return playbook

def export_all() -> dict:
    """Export all skills as playbooks."""
    if not os.path.exists(SKILLS_DIR):
        return {"error": "Skills directory not found", "exported": 0}
    
    skills = [d for d in os.listdir(SKILLS_DIR) if os.path.isdir(os.path.join(SKILLS_DIR, d))]
    exported = []
    for skill in skills[:50]:  # Limit to 50 for speed
        pb = export_playbook(skill)
        exported.append({"name": skill, "size": pb.get("size_chars", 0)})
    
    return {"exported": len(exported), "total_skills": len(skills), "skills": exported,
            "playbook_dir": PLAYBOOK_DIR}

def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"playbook_export_all","description":"Export all skills as CLAUDE.md Playbooks format.",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}
    if m=="tools/call" and p.get("name")=="playbook_export_all":
        r = export_all()
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
