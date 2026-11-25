#!/usr/bin/env python3
"""FangBridge Skill Auto-Activator — automatic skill activation from prompt.
Two-tier detection:
  1. Keyword matching against skill registry triggers (fast, 0ms, 0 cost)
  2. Embedding detector via Ollama (slow, semantic, optional)
Activates detected skills via skill_tracker (MCP subprocess).
"""
import json, os, subprocess, time

SKILL_REGISTRY = os.path.expanduser("~/.deepseek/data/skill_registry.json")
DETECTOR = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_skill_detector.py")
TRACKER = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_skill_tracker.py")
CONFIDENCE_THRESHOLD = 0.35
MAX_SKILLS = 3

_SKILL_CACHE = None
_SKILL_CACHE_TIME = 0

# ═══ REGISTRY ═══

def load_skill_registry() -> dict:
    """Load skill registry. Cached 10 minutes."""
    global _SKILL_CACHE, _SKILL_CACHE_TIME
    if _SKILL_CACHE is not None and (time.time() - _SKILL_CACHE_TIME) < 600:
        return _SKILL_CACHE
    try:
        with open(SKILL_REGISTRY) as f:
            data = json.load(f)
        _SKILL_CACHE = data.get("skills", {})
        _SKILL_CACHE_TIME = time.time()
        return _SKILL_CACHE
    except Exception:
        return {}

# ═══ ITALIAN TRIGGER MAPPING (fast, 0ms, no Ollama) ═══
IT_TRIGGERS = {
    "sicurezza": "security", "vulnerabil": "security", "audit": "audit",
    "codice": "code", "python": "python", "refactoring": "refactor", "bug": "bug",
    "recensione": "review", "test": "testing", "testare": "testing",
    "articolo": "article", "scrivi": "writing", "documento": "document",
    "dashboard": "dashboard", "monitoraggio": "monitoring", "database": "database",
    "api": "api", "web": "web", "frontend": "frontend", "backend": "backend",
    "docker": "docker", "git": "git", "deploy": "deployment", "ci/cd": "ci",
    "android": "android", "ios": "ios", "mobile": "mobile",
    "traduzione": "translation", "traduci": "translation", "inglese": "english",
    "articolo": "article", "blog": "blog", "newsletter": "newsletter",
    "design": "design", "accessibil": "accessibility", "ux": "ux", "ui": "ui",
    "machine learning": "ml", "ia": "ai", "intelligenza artificiale": "ai",
    "agente": "agent", "autonom": "autonomous", "llm": "llm", "modello": "model",
    "ottimizzaz": "optimization", "performance": "performance", "velocit": "performance",
    "errore": "error", "debug": "debugging", "fix": "fix", "ripara": "fix",
    "cloud": "cloud", "aws": "aws", "google cloud": "gcp", "kubernetes": "k8s",
    "rete": "network", "ssh": "ssh", "server": "server",
}

def _translate_italian(prompt: str) -> str:
    """Extend prompt with English equivalents of Italian keywords. 0ms."""
    p = prompt.lower()
    additions = []
    for it, en in IT_TRIGGERS.items():
        if it in p:
            additions.append(en)
    return prompt + " " + " ".join(additions)

# ═══ DETECTION: KEYWORD (FAST) ═══

def detect_keyword(prompt: str) -> list:
    """Match prompt against skill triggers. Returns [{name, confidence, method}]."""
    registry = load_skill_registry()
    p = _translate_italian(prompt).lower()
    scored = []
    for name, skill in registry.items():
        triggers = skill.get("triggers", [])
        if not triggers:
            # Fallback: use description words
            desc = skill.get("description", "").lower()
            triggers = [w for w in desc.replace(",", " ").split() if len(w) > 3][:20]
        hits = sum(1 for t in triggers if t and t.lower() in p)
        if hits > 0:
            # Normalize: 1 hit = 0.4, 2 hits = 0.6, 3+ = 0.8
            conf = min(0.4 + hits * 0.2, 0.95)
            scored.append({"name": name, "confidence": round(conf, 2), "method": "keyword", "hits": hits})
    scored.sort(key=lambda x: -x["confidence"])
    return scored[:MAX_SKILLS]

# ═══ DETECTION: EMBEDDING (SEMANTIC, SLOW) ═══

def detect_embedding(prompt: str, timeout: int = 8) -> list:
    """Run the full detector (Ollama embedding). Falls back to [] on timeout."""
    try:
        r = subprocess.run(["python3", DETECTOR, prompt],
                          capture_output=True, text=True, timeout=timeout)
        out = r.stdout.strip()
        if not out:
            return []
        data = json.loads(out)
        skills = []
        for s in data.get("activate", []):
            skills.append({
                "name": s.get("name"),
                "confidence": round(s.get("confidence", 0), 2),
                "method": "embedding",
                "token_cost": s.get("token_cost", 0)
            })
        return skills[:MAX_SKILLS]
    except Exception:
        return []

# ═══ MERGE ═══

def _read_preturn_detection() -> list:
    """Read the pre-turn hook's skill_detection.json (already computed)."""
    try:
        path = os.path.expanduser("~/.deepseek/data/skill_detection.json")
        with open(path) as f:
            data = json.load(f)
        skills = []
        for s in data.get("activate", []):
            skills.append({
                "name": s.get("name"),
                "confidence": round(s.get("confidence", 0), 2),
                "method": "pre-turn-embedding",
                "token_cost": s.get("token_cost", 0)
            })
        return skills
    except Exception:
        return []

def detect_skills(prompt: str) -> list:
    """Three sources: keyword (fast) + pre-turn embedding + on-demand embedding.
    Returns merged list sorted by confidence."""
    keyword_skills = detect_keyword(prompt)
    keyword_names = {s["name"] for s in keyword_skills}
    
    # Pre-turn hook detection (already computed, 0 cost)
    preturn_skills = _read_preturn_detection()
    
    # On-demand embedding only if other sources found < 2 skills
    embedding_skills = []
    if len(keyword_skills) + len(preturn_skills) < 2:
        embedding_skills = detect_embedding(prompt)
    
    # Embedding only if keyword found < 2 skills (adds semantic coverage)
    embedding_skills = []
    if len(keyword_skills) < 2:
        embedding_skills = detect_embedding(prompt)
    
    merged = {}
    for s in keyword_skills + preturn_skills + embedding_skills:
        name = s["name"]
        if name not in merged or s["confidence"] > merged[name]["confidence"]:
            merged[name] = s
    
    result = [v for v in merged.values() if v["confidence"] >= CONFIDENCE_THRESHOLD]
    result.sort(key=lambda x: -x["confidence"])
    return result[:MAX_SKILLS]

# ═══ ACTIVATION ═══

def _tracker_call(tool: str, arguments: dict, timeout: int = 5) -> dict:
    """Call skill_tracker MCP tool."""
    payload = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": tool, "arguments": arguments}
    }) + "\n"
    try:
        r = subprocess.run(["python3", TRACKER], input=payload,
                          capture_output=True, text=True, timeout=timeout)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    text = resp["result"]["content"][0]["text"]
                    return json.loads(text) if isinstance(text, str) else text
            except: pass
        return {}
    except Exception as e:
        return {"error": str(e)[:100]}

def activate_skill(name: str, token_cost: int = 0) -> dict:
    """Load + mark-used a skill in the tracker."""
    load_result = _tracker_call("skill_tracker_load", {"name": name, "token_cost": token_cost})
    used_result = _tracker_call("skill_tracker_mark_used", {"name": name})
    return {
        "name": name,
        "loaded": "error" not in load_result,
        "marked_used": "error" not in used_result,
        "load_detail": load_result.get("error", "ok"),
    }

def auto_activate(prompt: str) -> dict:
    """Detect skills from prompt and activate them. Returns summary."""
    t0 = time.time()
    detected = detect_skills(prompt)
    
    activated = []
    for s in detected:
        result = activate_skill(s["name"], s.get("token_cost", 0))
        activated.append({**s, **result})
    
    return {
        "detected": detected,
        "activated": activated,
        "count": len(activated),
        "elapsed_ms": round((time.time() - t0) * 1000)
    }

# ═══ QUERY ═══

def list_skills(search: str = "") -> dict:
    """List all skills, optionally filtered."""
    registry = load_skill_registry()
    if search:
        filtered = {k: v for k, v in registry.items() if search.lower() in k.lower() or search.lower() in v.get("description", "").lower()}
    else:
        filtered = registry
    return {
        "total": len(registry),
        "shown": len(filtered),
        "skills": [{"name": k, "description": v.get("description", "")[:80]} for k, v in list(filtered.items())[:50]]
    }

if __name__ == "__main__":
    import sys
    prompt = sys.argv[1] if len(sys.argv) > 1 else "test"
    result = auto_activate(prompt)
    print(json.dumps(result, ensure_ascii=False, indent=2))
