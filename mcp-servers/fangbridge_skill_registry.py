#!/usr/bin/env python3
"""
FangBridge Skill Registry — Scanner & Generator.
Scans all SKILL.md files in ~/.deepseek/skills/ and generates a structured
skill_registry.json with triggers, tools, MCP servers, token costs.

Usage:
  python3 fangbridge_skill_registry.py [--scan] [--output PATH]

Modes:
  --scan     Re-scan skills directory and regenerate the registry
  (no flag)  Read existing registry from stdout (for use by detector)
"""

import json, os, re, sys, urllib.request, urllib.error
from pathlib import Path
from datetime import datetime

SKILLS_DIR = os.path.expanduser("~/.deepseek/skills")
REGISTRY_PATH = os.path.expanduser("~/.deepseek/data/skill_registry.json")
os.makedirs(os.path.dirname(REGISTRY_PATH), exist_ok=True)

# ─── Trigger pattern generators (domain-specific keywords) ───

TRIGGER_MAP = {
    "documents": {
        "keywords": [
            "documento", "docx", "word", "lettera", "memo", "report",
            "contratto", "modulo", "verbale", "certificato", "relazione",
            "crea documento", "scrivi documento", "document", "create doc",
            "word processor", "modifica documento", "edit doc",
        ],
        "neg_keywords": ["pdf", "foglio", "excel", "slide", "presentazione"],
    },
    "pdf": {
        "keywords": [
            "pdf", "estrai pdf", "unisci pdf", "dividi pdf", "ruota pdf",
            "firma pdf", "ocr", "watermark", "compila pdf", "modulo pdf",
            "proteggi pdf", "decrypt pdf", "extract pdf", "merge pdf",
            "split pdf", "rotate pdf", "sign pdf", "unire", "unione",
            "aggiungere", "rimuovi pagine", "converti in pdf", "da word a pdf",
            "da pdf a", "lettura pdf", "leggi pdf", "apri pdf",
        ],
    },
    "spreadsheets": {
        "keywords": [
            "excel", "xlsx", "csv", "foglio", "foglio di calcolo", "tabella",
            "dati", "grafico", "pivot", "formula", "colonna", "riga",
            "spreadsheet", "sheet", "csv", "tsv", "tabular",
            "analizza dati", "pulisci dati", "data cleaning",
        ],
        "neg_keywords": ["word", "docx", "pdf", "slide"],
    },
    "presentations": {
        "keywords": [
            "presentazione", "slide", "powerpoint", "pptx", "deck",
            "presentazione aziendale", "pitch", "keynote",
            "crea slide", "presentation", "slideshow",
        ],
    },
    "system-ops": {
        "keywords": [
            "sistema", "ram", "cpu", "disco", "processo", "freeze",
            "health", "salute", "backup", "cleanup", "pulizia",
            "rete", "network", "ping", "dns", "porta", "port",
            "monitor", "servizio", "service", "systemd", "timer",
            "diagnostica", "diagnostic", "lento", "slow",
            "spazio disco", "disk space", "memoria piena",
        ],
    },
    "delegate": {
        "keywords": [
            "delega", "sub-agente", "parallel", "parallelo",
            "esplora", "analizza codice", "review codice",
            "multi-file", "refactor", "refactoring",
            "delegate", "subagent", "spawn agent",
        ],
    },
    "mcp-builder": {
        "keywords": [
            "mcp", "server mcp", "crea mcp", "tool mcp",
            "stdio", "http sse", "json-rpc",
            "mcp server", "create mcp", "build mcp",
            "aggiungi mcp", "add mcp",
        ],
    },
    "feishu": {
        "keywords": [
            "feishu", "lark", "飞书", "webhook feishu",
            "bot feishu", "messaggio feishu", "documento feishu",
            "feishu message", "feishu doc",
        ],
    },
    "fangbridge-menu": {
        "keywords": [
            "fang", "stato sistema", "/stato", "/backup",
            "/rete", "/servizi", "/memoria", "/audit",
            "dashboard", "fangbridge", "mega_health",
            "stato fangbridge",
        ],
    },
    "v4-best-practices": {
        "keywords": [
            "v4", "deepseek-v4", "thinking mode", "plan",
            "piano", "architettura", "design",
            "best practice", "verifica", "verify",
        ],
        "contextual": True,  # always loaded for complex tasks, not keyword-triggered
    },
    "getting-started": {
        "keywords": [
            "inizia", "setup", "configura", "nuovo progetto",
            "workspace", "getting started", "inizializza",
            "diagnostica repo", "repo diagnostics",
        ],
    },
    "skill-creator": {
        "keywords": [
            "crea skill", "nuova skill", "skill creator",
            "scrivi skill", "create skill", "nuova capacità",
        ],
    },
    "skill-installer": {
        "keywords": [
            "installa skill", "aggiorna skill", "rimuovi skill",
            "community skill", "github skill",
            "install skill", "update skill", "remove skill",
        ],
    },
    "plugin-creator": {
        "keywords": [
            "plugin", "crea plugin", "scaffold plugin",
            "estensione", "create plugin", "nuovo plugin",
        ],
    },
}

# ─── Token cost estimates (char count of SKILL.md ÷ 4 ≈ tokens) ───

def estimate_tokens(filepath: str) -> int:
    try:
        with open(filepath) as f:
            return len(f.read()) // 4
    except:
        return 800

# ─── MCP server mapping ───

SKILL_MCP_MAP = {
    "system-ops": ["sys-core"],
    "delegate": [],  # uses agent_open/eval/close (native tools)
    "fangbridge-menu": [],  # uses fang() shell tool
    "mcp-builder": [],  # uses deepseek CLI
    "feishu": [],  # API-based, no local MCP
}

# ─── YAML frontmatter parser ───

def parse_frontmatter(content: str) -> dict:
    """Extract YAML frontmatter from SKILL.md (simple parser, no pyyaml needed)."""
    if not content.startswith("---"):
        return {}
    end = content.find("---", 3)
    if end == -1:
        return {}
    fm_text = content[3:end].strip()
    result = {}
    for line in fm_text.split("\n"):
        line = line.strip()
        if ":" in line:
            key, _, val = line.partition(":")
            result[key.strip()] = val.strip()
    return result

# ─── Main scanner ───

def scan_skills() -> dict:
    """Scan all SKILL.md files and build the registry."""
    registry = {"generated_at": datetime.now().isoformat(), "skills": {}}
    skills_dir = Path(SKILLS_DIR)

    for skill_dir in sorted(skills_dir.iterdir()):
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue

        skill_name = skill_dir.name
        content = skill_md.read_text(encoding="utf-8")
        fm = parse_frontmatter(content)

        # Get triggers from curated map or auto-generate
        trigger_data = TRIGGER_MAP.get(skill_name, {})
        if not trigger_data:
            trigger_data = _auto_triggers(skill_name, fm.get("description", ""), content)

        registry["skills"][skill_name] = {
            "path": str(skill_md),
            "name": fm.get("name", skill_name),
            "description": fm.get("description", ""),
            "triggers": trigger_data.get("keywords", [skill_name.replace("-", " ")]),
            "neg_triggers": trigger_data.get("neg_keywords", []),
            "contextual": trigger_data.get("contextual", False),
            "token_cost_approx": estimate_tokens(str(skill_md)),
            "priority": _get_priority(skill_name),
            "unload_after_turns": 0,
            "mcp_servers": SKILL_MCP_MAP.get(skill_name, []),
            "tools_used": _infer_tools(skill_name, content),
            "hands_capable": skill_name in ("system-ops", "fangbridge-menu"),
            "engram_context": f"skill_{skill_name}",
            "conflicts_with": [],
            "family": _auto_assign_family(skill_name, fm.get("description", "")),
        }

    # Pre-compute embeddings for all skills (all-minilm, local, 0EUR)
    _add_embeddings(registry)
    
    return registry

# ─── Embedding pre-computation ───

OLLAMA_EMBED_URL = "http://localhost:11434/api/embed"
EMBED_MODEL = "all-minilm"

def _embed_text(text: str) -> list:
    """Get embedding from local Ollama. Empty list on failure."""
    if not text or not text.strip():
        return []
    try:
        data = json.dumps({"model": EMBED_MODEL, "input": text[:500]}).encode()
        req = urllib.request.Request(OLLAMA_EMBED_URL, data=data,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            result = json.loads(r.read())
            return result.get("embeddings", [[]])[0]
    except Exception:
        return []

def _add_embeddings(registry: dict):
    """Pre-compute embeddings for all skill descriptions. Skips if Ollama offline."""
    skills = registry.get("skills", {})
    if not skills:
        return
    
    # Test one embedding first
    test_emb = _embed_text("test")
    if not test_emb:
        print("[registry] Ollama embedding unavailable — skipping pre-compute")
        return
    
    count = 0
    for name, skill in skills.items():
        if skill.get("embedding") and len(skill["embedding"]) == len(test_emb):
            continue  # Already has valid embedding
        desc = skill.get("description", name)
        emb = _embed_text(desc)
        if emb:
            skill["embedding"] = emb
            count += 1
    
    print(f"[registry] Pre-computed embeddings: {count}/{len(skills)} skills")

# ─── Skill families: broad domains → specific ECC skills ───
# When a user query mentions a family keyword, ALL skills in that family get a boost.

SKILL_FAMILIES = {
    "security": {
        "keywords": ["sicurezza", "security", "audit sicurezza", "vulnerabilità", "vulnerability", "penetration", "owasp"],
        "skills": [],  # auto-populated by scan
    },
    "testing": {
        "keywords": ["test", "testing", "pytest", "junit", "unit test", "integration test", "e2e", "coverage"],
        "skills": [],
    },
    "react": {
        "keywords": ["react", "jsx", "hooks", "componente react", "next.js", "redux"],
        "skills": [],
    },
    "docker": {
        "keywords": ["docker", "container", "containerizza", "dockerfile", "compose", "kubernetes", "k8s"],
        "skills": [],
    },
    "api": {
        "keywords": ["api", "rest", "graphql", "endpoint", "openapi", "swagger", "autenticazione", "oauth"],
        "skills": [],
    },
    "database": {
        "keywords": ["database", "sql", "postgresql", "mysql", "migration", "migrazione", "query", "index"],
        "skills": [],
    },
    "mobile": {
        "keywords": ["android", "ios", "swift", "kotlin", "compose", "swiftui", "flutter", "react native"],
        "skills": [],
    },
    "cloud": {
        "keywords": ["aws", "azure", "gcp", "cloud", "deploy", "serverless", "lambda", "s3", "ec2"],
        "skills": [],
    },
    "python": {
        "keywords": ["python", "django", "flask", "fastapi", "pip", "pytest", "pydantic"],
        "skills": [],
    },
}

def _auto_assign_family(skill_name: str, description: str) -> str:
    """Assign a skill to a family based on name/description keyword match."""
    desc_lower = description.lower()
    name_lower = skill_name.lower()
    for family, info in SKILL_FAMILIES.items():
        for kw in info["keywords"]:
            if kw in name_lower or kw in desc_lower:
                return family
    return None

# ─── Auto trigger generation for skills without curated keywords ───

# Common English stopwords to filter out
_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "can", "shall", "to", "of", "in", "for",
    "on", "with", "at", "by", "from", "as", "into", "through", "during",
    "before", "after", "above", "below", "between", "and", "but", "or",
    "nor", "not", "so", "yet", "both", "either", "neither", "each",
    "every", "all", "any", "few", "more", "most", "other", "some",
    "such", "no", "only", "own", "same", "than", "too", "very",
    "just", "this", "that", "these", "those", "it", "its",
    "use", "when", "where", "how", "what", "which", "who",
    "also", "using", "used", "via", "per", "new", "set",
}

def _auto_triggers(name: str, description: str, content: str) -> dict:
    """Auto-generate trigger keywords from skill name and description."""
    keywords = []
    
    # 1. Skill name parts (split on hyphens)
    name_parts = name.replace("-", " ").replace("_", " ").split()
    keywords.extend([p.lower() for p in name_parts if len(p) > 2])
    
    # 2. Description: extract meaningful words (non-stopwords, >3 chars)
    desc_words = re.findall(r'[a-zA-Z]{4,}', description.lower())
    for w in desc_words:
        if w not in _STOPWORDS and w not in keywords:
            keywords.append(w)
    
    # 3. Add the full name as a multi-word trigger
    full_name = name.replace("-", " ").replace("_", " ").strip()
    if " " in full_name:
        keywords.insert(0, full_name.lower())
    
    # 4. Add common Italian equivalents for key domains (heuristic)
    it_map = {
        "accessibility": ["accessibilità", "a11y", "wcag", "screen reader"],
        "security": ["sicurezza", "security audit", "vulnerabilità"],
        "testing": ["test", "unit test", "integration test", "pytest"],
        "react": ["react", "componente react", "hooks", "jsx"],
        "docker": ["docker", "container", "containerizza", "dockerfile"],
        "kubernetes": ["kubernetes", "k8s", "cluster", "deploy"],
        "api": ["api", "rest", "graphql", "endpoint", "openapi"],
        "database": ["database", "sql", "migration", "postgresql"],
        "blockchain": ["blockchain", "smart contract", "solidity", "web3"],
        "android": ["android", "kotlin", "compose", "mobile"],
        "ios": ["ios", "swift", "swiftui"],
        "python": ["python", "pip", "django", "flask"],
        "rust": ["rust", "cargo", "rustc"],
        "node": ["node", "express", "npm", "nestjs"],
        "performance": ["performance", "ottimizza", "velocizza", "benchmark"],
        "debugging": ["debug", "bug", "fix", "errore", "traceback"],
        "design": ["design", "ui", "ux", "interfaccia"],
        "devops": ["devops", "ci/cd", "pipeline", "github actions"],
    }
    
    for key, extra in it_map.items():
        if key in name.lower() or key in description.lower():
            keywords.extend(extra)
    
    # Deduplicate, limit to 30, keep order
    seen = set()
    result = []
    for k in keywords:
        if k not in seen:
            seen.add(k)
            result.append(k)
    
    return {"keywords": result[:10]}

def _get_priority(skill_name: str) -> int:
    """Assign priority based on usage frequency and importance."""
    priorities = {
        "system-ops": 9,
        "v4-best-practices": 8,
        "delegate": 8,
        "documents": 7,
        "spreadsheets": 7,
        "pdf": 7,
        "presentations": 6,
        "fangbridge-menu": 6,
        "getting-started": 5,
        "mcp-builder": 5,
        "skill-creator": 4,
        "skill-installer": 4,
        "plugin-creator": 3,
        "feishu": 3,
    }
    return priorities.get(skill_name, 5)

def _infer_tools(skill_name: str, content: str) -> list:
    """Infer tools used from SKILL.md content."""
    tool_map = {
        "documents": ["python-docx", "pandoc", "exec_shell"],
        "pdf": ["pdftotext", "qpdf", "pypdf", "exec_shell", "read_file"],
        "spreadsheets": ["openpyxl", "pandas", "exec_shell"],
        "presentations": ["python-pptx", "exec_shell"],
        "system-ops": ["process_manage", "network_diag", "shell_safe", "exec_shell"],
        "delegate": ["agent_open", "agent_eval", "agent_close"],
        "mcp-builder": ["exec_shell", "write_file", "validate_data"],
        "skill-creator": ["write_file", "list_dir", "validate_data"],
    }
    return tool_map.get(skill_name, ["read_file", "exec_shell"])

# ─── CLI ───

if __name__ == "__main__":
    if "--scan" in sys.argv:
        registry = scan_skills()
        output_path = REGISTRY_PATH
        for i, arg in enumerate(sys.argv):
            if arg == "--output" and i + 1 < len(sys.argv):
                output_path = sys.argv[i + 1]
        with open(output_path, "w") as f:
            json.dump(registry, f, indent=2, ensure_ascii=False)
        print(f"[registry] Written {len(registry['skills'])} skills → {output_path}")
    else:
        # Read mode: output current registry
        if os.path.exists(REGISTRY_PATH):
            with open(REGISTRY_PATH) as f:
                data = json.load(f)
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print('{"error": "Registry not found. Run with --scan first."}')
