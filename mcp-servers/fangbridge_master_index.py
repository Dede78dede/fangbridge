#!/usr/bin/env python3
"""
FangBridge Master Index — Indici gerarchici per tutti i componenti.
Genera 4 indici JSON consultabili dal TUI a costo 0:
  services_index.json — tutti i 113 MCP server con tool, descrizione, categoria
  skills_index.json   — 276 skill ECC con embedding, famiglia, agent mapping
  hooks_index.json    — hook pre/post turn con step, timing, funzione
  templates_index.json — template YAML, briefing, pipeline
0€, ~2 MB RAM.
"""

import json
import os
import time

BASE = os.path.expanduser("~/.deepseek")
INDEX_DIR = os.path.expanduser("~/.deepseek/data/indices")
os.makedirs(INDEX_DIR, exist_ok=True)


# ═══ 1. SERVICES INDEX ═══
def build_services_index():
    """Indice di tutti i server MCP con metadata."""
    mcp_file = os.path.join(BASE, "mcp.json")
    with open(mcp_file) as f:
        mcp = json.load(f)

    index = {"total": len(mcp["servers"]), "generated_at": time.time(), "services": {}}

    for name, cfg in mcp["servers"].items():
        enabled = cfg.get("enabled", True)
        note = cfg.get("_note", "")
        args = cfg.get("args", [])
        py_file = args[0] if args else "?"

        # Categorize
        category = "core"
        if "background" in note.lower() or "background" in name.lower():
            category = "background"
        elif "skill" in name:
            category = "skill-system"
        elif "memory" in name or "engram" in name:
            category = "memory"
        elif "gateway" in name or "llm" in name:
            category = "gateway"
        elif "claw" in name or "ssh" in name or "dbus" in name:
            category = "claw"
        elif "code" in name or "writer" in name:
            category = "code"
        elif "sentinel" in name or "heal" in name:
            category = "monitoring"
        elif "apt" in name or "sys" in name:
            category = "system"
        elif "codewhale" in name:
            category = "codewhale"
        elif "pipeline" in name or "decision" in name:
            category = "orchestration"
        elif "math" in name or "doc" in name or "translate" in name:
            category = "tools"

        index["services"][name] = {
            "enabled": enabled,
            "category": category,
            "file": os.path.basename(py_file) if py_file != "?" else "?",
            "note": note,
        }

    with open(os.path.join(INDEX_DIR, "services_index.json"), "w") as f:
        json.dump(index, f, indent=2)
    return index


# ═══ 2. SKILLS INDEX ═══
def build_skills_index():
    """Indice delle 276 skill con embedding e mapping agenti."""
    reg_file = os.path.join(BASE, "data", "skill_registry.json")
    with open(reg_file) as f:
        reg = json.load(f)

    skills = reg.get("skills", {})
    index = {
        "total": len(skills),
        "generated_at": time.time(),
        "by_category": {},
        "skills": {},
    }

    for name, info in skills.items():
        family = info.get("family", "general")
        has_embedding = bool(info.get("embedding"))
        description = info.get("description", "")[:100]

        index["skills"][name] = {
            "family": family,
            "has_embedding": has_embedding,
            "description": description,
        }
        index["by_category"].setdefault(family, []).append(name)

    with open(os.path.join(INDEX_DIR, "skills_index.json"), "w") as f:
        json.dump(index, f, indent=2)
    return index


# ═══ 3. HOOKS INDEX ═══
def build_hooks_index():
    """Indice degli hook pre/post turn con step e funzione."""
    hooks_dir = os.path.join(BASE, "hooks")
    index = {"generated_at": time.time(), "hooks": {}}

    for hook_file in sorted(os.listdir(hooks_dir)):
        if not hook_file.endswith(".sh"):
            continue
        fpath = os.path.join(hooks_dir, hook_file)
        with open(fpath) as f:
            content = f.read()

        # Extract step comments
        steps = []
        for line in content.split("\n"):
            if "═══" in line and (
                "STEP" in line.upper() or any(f"{i}." in line for i in range(20))
            ):
                steps.append(line.strip().replace("#", "").strip())

        lines = len(content.split("\n"))
        index["hooks"][hook_file] = {
            "lines": lines,
            "steps_visible": len(steps),
            "steps": steps[:15],
        }

    with open(os.path.join(INDEX_DIR, "hooks_index.json"), "w") as f:
        json.dump(index, f, indent=2)
    return index


# ═══ 4. TEMPLATES INDEX ═══
def build_templates_index():
    """Indice dei template: pipeline, briefing, prompt."""
    index = {"generated_at": time.time(), "templates": {}}

    # Pipeline templates
    pipes_dir = os.path.join(BASE, "data", "pipelines")
    if os.path.exists(pipes_dir):
        for fname in sorted(os.listdir(pipes_dir)):
            if fname.endswith(".json"):
                with open(os.path.join(pipes_dir, fname)) as f:
                    pipe = json.load(f)
                index["templates"][f"pipeline/{fname}"] = {
                    "name": pipe.get("name", fname),
                    "steps": len(pipe.get("steps", [])),
                    "description": pipe.get("description", ""),
                }

    # Compact prompts
    for prompt_file in ["global_compact.md", "global.md"]:
        fpath = os.path.join(BASE, prompt_file)
        if os.path.exists(fpath):
            with open(fpath) as f:
                content = f.read()
            index["templates"][f"prompt/{prompt_file}"] = {
                "words": len(content.split()),
                "sections": content.count("##"),
            }

    with open(os.path.join(INDEX_DIR, "templates_index.json"), "w") as f:
        json.dump(index, f, indent=2)
    return index


def build_all():
    return {
        "services": build_services_index()["total"],
        "skills": build_skills_index()["total"],
        "hooks": build_hooks_index()["hooks"].keys(),
        "templates": build_templates_index()["templates"].keys(),
    }


# ═══ MCP Handler ═══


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
                        "name": "index_build_all",
                        "description": "Build all 4 indices (services, skills, hooks, templates). 0€.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "index_query",
                        "description": "Query an index by name. E.g. 'services', 'skills', 'hooks', 'templates'.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "query": {"type": "string"},
                            },
                            "required": ["name"],
                        },
                    },
                ]
            },
        }
    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "index_build_all":
            r = build_all()
        elif t == "index_query":
            idx_name = a.get("name", "services")
            idx_file = os.path.join(INDEX_DIR, f"{idx_name}_index.json")
            if os.path.exists(idx_file):
                with open(idx_file) as f:
                    r = json.load(f)
                # If query specified, filter
                q = a.get("query", "")
                if q and isinstance(r, dict):
                    r = {k: v for k, v in r.items() if q.lower() in str(v).lower()}
            else:
                r = {
                    "error": f"Index '{idx_name}' not found. Available: services, skills, hooks, templates"
                }
        else:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "error": {"code": -32601, "message": "Unknown"},
            }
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
