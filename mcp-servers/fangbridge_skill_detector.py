#!/usr/bin/env python3
"""
FangBridge Skill Detector v2.0 — Semantic embedding + Keyword fallback.
Uses all-minilm (local Ollama, 0EUR, 0 token) for semantic matching.
Falls back to keyword TF-IDF if Ollama is unavailable.

Usage:
  python3 fangbridge_skill_detector.py "<user message>"
  echo "<user message>" | python3 fangbridge_skill_detector.py
"""

import json, os, re, sys, urllib.request, urllib.error
from collections import Counter
from pathlib import Path

REGISTRY_PATH = os.path.expanduser("~/.deepseek/data/skill_registry.json")
ACTIVATION_LOG = os.path.expanduser("~/.deepseek/logs/skill_detector.log")
os.makedirs(os.path.dirname(ACTIVATION_LOG), exist_ok=True)

CONFIDENCE_THRESHOLD = 0.35
MAX_SKILLS = 3
OLLAMA_EMBED_URL = "http://localhost:11434/api/embed"
OLLAMA_CHAT_URL = "http://localhost:11434/api/generate"
EMBED_MODEL = "all-minilm"
TRANSLATE_MODEL = "gemma3:1b"

# Italian detection: common Italian function words
_IT_WORDS = {
    # Articles & prepositions
    "il", "lo", "la", "i", "gli", "le", "un", "uno", "una",
    "di", "a", "da", "in", "con", "su", "per", "tra", "fra",
    "del", "della", "dei", "delle", "al", "alla", "ai", "agli", "alle",
    "nel", "nella", "nei", "negli", "nelle", "sul", "sulla",
    # Pronouns & common words
    "e", "ed", "o", "ma", "che", "chi", "cui", "non", "si",
    "mi", "ti", "ci", "vi", "è", "sono", "ho", "hai", "ha",
    "questo", "questa", "questi", "queste", "quello", "quella", "quelli", "quelle",
    "fare", "fai", "fa", "fanno", "fatto", "essere", "stato", "stata",
    "come", "cosa", "dove", "quando", "perché", "quale", "quali",
    "più", "meno", "molto", "molta", "molti", "molte", "poco", "poca",
    "tutto", "tutta", "tutti", "tutte", "altro", "altra", "altri", "altre",
    "io", "tu", "lui", "lei", "noi", "voi", "loro", "me", "te",
    # Verb forms (common)
    "devo", "devi", "deve", "dobbiamo", "dovete", "devono",
    "posso", "puoi", "può", "possiamo", "potete", "possono",
    "voglio", "vuoi", "vuole", "vogliamo", "volete", "vogliono",
    # Task-related
    "crea", "creare", "scrivi", "scrivere", "leggi", "leggere",
    "analizza", "analizzare", "correggi", "correggere",
    "ottimizza", "ottimizzare", "trova", "trovare",
}

def _is_italian(text: str) -> bool:
    """Heuristic: >25% of words are Italian function words -> Italian."""
    words = set(text.lower().split())
    if not words:
        return False
    it_count = sum(1 for w in words if w in _IT_WORDS)
    return it_count / len(words) > 0.25

# Simple translation cache to avoid re-translating repeated phrases
import hashlib
_TRANSLATION_CACHE_FILE = os.path.expanduser("~/.deepseek/data/translation_cache.json")

def _load_translation_cache() -> dict:
    try:
        with open(_TRANSLATION_CACHE_FILE) as f:
            return json.load(f)
    except: return {}

def _save_translation_cache(cache: dict):
    try:
        with open(_TRANSLATION_CACHE_FILE, 'w') as f:
            json.dump(cache, f)
    except: pass

def _translate_it_to_en(text: str) -> str:
    """Translate Italian to English using cache + local Ollama. Returns original on failure."""
    if not _is_italian(text):
        return text
    
    # Check cache first
    text_hash = hashlib.md5(text.encode()).hexdigest()[:12]
    cache = _load_translation_cache()
    if text_hash in cache:
        return cache[text_hash]
    
    prompt = f"Translate this Italian text to English. Return ONLY the English translation, no explanations:\n\n{text}"
    data = json.dumps({
        "model": TRANSLATE_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"num_predict": 200, "temperature": 0.0}
    }).encode()
    
    try:
        req = urllib.request.Request(OLLAMA_CHAT_URL, data=data,
                                     headers={"Content-Type": "application/json"})
        # Wait up to 60s — model may need cold-start load on CPU
        with urllib.request.urlopen(req, timeout=60) as r:
            result = json.loads(r.read())
            translation = result.get("response", "").strip()
            translation = translation.replace("English translation:", "").replace("Translation:", "").strip()
            if translation and len(translation) > 10:
                # Save to cache
                cache[text_hash] = translation
                _save_translation_cache(cache)
                return translation
    except Exception:
        pass
    return text  # Fallback: use original text

# ═══ Embedding ═══════════════════════════════════════════

def _embed_text(text: str) -> list:
    """Get embedding vector from local Ollama. Returns empty list on failure."""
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

def _cosine_similarity(a: list, b: list) -> float:
    """Cosine similarity between two vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)

# ═══ Legacy Keyword (fallback) ═══════════════════════════

_IT_SUFFIXES = [
    "zione", "zioni", "mento", "menti", "tore", "trice", "tori", "trici",
    "bile", "bili", "oso", "osa", "osi", "ose", "ita", "ezza", "ezze",
    "are", "ere", "ire", "ato", "ito", "uto", "ata", "ita", "uta",
    "ati", "iti", "uti", "ate", "ite", "ute", "ando", "endo",
    "ante", "ente", "anti", "enti", "abile", "ibili", "evole", "evoli",
    "ico", "ica", "ici", "iche", "ismo", "ismi", "ista", "iste", "isti",
]

_EN_SUFFIXES = [
    "ational", "tional", "ization", "isation", "alism", "alisms",
    "iveness", "fulness", "ousness", "alities", "alize", "alise",
    "ments", "ment", "ness", "ing", "ings", "able", "ible",
    "tion", "sion", "ance", "ence", "ities",
    "ed", "ly", "er", "est", "es", "ies", "'s",
]

def _stem_word(word: str) -> str:
    if len(word) <= 3:
        return word
    orig = word
    for suf in sorted(_IT_SUFFIXES, key=len, reverse=True):
        if word.endswith(suf) and len(word) - len(suf) >= 3:
            word = word[:-len(suf)]
            break
    if word == orig:
        for suf in sorted(_EN_SUFFIXES, key=len, reverse=True):
            if word.endswith(suf) and len(word) - len(suf) >= 3:
                word = word[:-len(suf)]
                break
    return word

def normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[.,!?;:'\"()\[\]{}<>/\\@#$%^&*+=<>|~`]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def tokenize(text: str) -> list:
    words = normalize(text).split()
    tokens = list(words)
    for i in range(len(words) - 1):
        tokens.append(f"{words[i]} {words[i+1]}")
    for i in range(len(words) - 2):
        tokens.append(f"{words[i]} {words[i+1]} {words[i+2]}")
    for w in words:
        stem = _stem_word(w)
        if stem != w and len(stem) >= 2:
            tokens.append(stem)
    return tokens

def score_skill_keyword(message: str, skill: dict) -> float:
    msg_tokens = set(tokenize(message))
    triggers = skill.get("triggers", [])
    neg_triggers = skill.get("neg_triggers", [])
    if not triggers:
        return 0.0
    matches = 0
    total_weight = 0.0
    for trigger in triggers:
        trigger_norm = normalize(trigger)
        trigger_parts = trigger_norm.split()
        trigger_len = len(trigger_parts)
        weight = min(trigger_len, 3)
        if trigger_norm in msg_tokens:
            matches += 1
            total_weight += weight
        elif trigger_len >= 2:
            if all(p in msg_tokens for p in trigger_parts):
                matches += 1
                total_weight += weight * 0.6
        elif trigger_len == 1:
            if trigger_norm in msg_tokens:
                matches += 1
                total_weight += weight
    if matches == 0:
        return 0.0
    match_density = min(matches / 3.0, 1.0)
    avg_weight = total_weight / matches
    weight_quality = min(avg_weight / 3.0, 1.0)
    neg_hits = sum(1 for neg in neg_triggers if normalize(neg) in msg_tokens or any(w in msg_tokens for w in normalize(neg).split()))
    neg_penalty = min(neg_hits * 0.30, 0.6)
    confidence = (match_density * 0.55 + weight_quality * 0.45) - neg_penalty
    return round(max(0.0, min(confidence, 1.0)), 4)

# ═══ Main Detector ═══════════════════════════════════════

COMPLEXITY_INDICATORS = [
    "architettura", "design pattern", "refactor", "multi-file",
    "sistema complesso", "security", "sicurezza", "ottimizza",
    "debugga", "analizza", "pipeline", "workflow",
    "architecture", "refactoring", "optimization", "pipeline",
]

def _classify_complexity(message: str) -> dict:
    """Classify request complexity: SIMPLE, MEDIUM, or COMPLEX.
    Used by gateway to route to appropriate model tier."""
    words = message.split()
    word_count = len(words)
    msg_lower = message.lower()
    has_code = bool(re.search(r'```|`[^`]+`|def |function |class |import |async ', message))
    
    # Domain signals that indicate non-trivial tasks
    complex_domains = ['refactor', 'migrate', 'migrazione', 'ottimizza', 'architettura',
                       'security', 'sicurezza', 'pipeline', 'multi-file', 'debug', 'bug']
    medium_domains = ['deploy', 'deploya', 'create', 'crea', 'build', 'test', 'configure',
                      'configura', 'review', 'analizza', 'analyze', 'docker', 'kubernetes',
                      'scrivi', 'scrive', 'write', 'genera', 'generate', 'api', 'database']
    
    has_complex_domain = any(d in msg_lower for d in complex_domains)
    has_medium_domain = any(d in msg_lower for d in medium_domains)
    
    # Simple lookup questions: "what is X?", "come fare X?", "cos'è X?"
    is_question = msg_lower.startswith(('what', 'come', 'cos', 'chi', 'dove', 'quando', 'perché', 'how', 'why', 'when'))
    
    if has_complex_domain or word_count > 40 or (has_code and word_count > 20):
        level = "COMPLEX"
        route = "deepseek_pro"
    elif (has_medium_domain and not is_question) or has_code or word_count > 10:
        level = "MEDIUM"
        route = "deepseek_flash"
    else:
        level = "SIMPLE"
        route = "ollama_local"
    
    return {"level": level, "route": route, "word_count": word_count, "has_code": has_code}

def is_complex_task(message: str) -> bool:
    msg_lower = normalize(message)
    indicators = sum(1 for ind in COMPLEXITY_INDICATORS if ind in msg_lower)
    return indicators >= 2 or len(message.split()) > 30

def detect(message: str) -> dict:
    if not os.path.exists(REGISTRY_PATH):
        return {"error": "Registry not found"}

    with open(REGISTRY_PATH) as f:
        registry = json.load(f)

    skills = registry.get("skills", {})
    
    # Translate Italian to English for better semantic matching
    embed_text = _translate_it_to_en(message) if _is_italian(message) else message
    
    msg_embedding = _embed_text(embed_text)
    use_embedding = bool(msg_embedding)
    
    translation_used = embed_text != message
    
    results = []
    contextual = []

    for name, skill in skills.items():
        if skill.get("contextual", False):
            if is_complex_task(message):
                contextual.append(name)
            continue

        if use_embedding:
            skill_emb = skill.get("embedding")
            kw_score = score_skill_keyword(message, skill)
            if skill_emb and len(skill_emb) == len(msg_embedding):
                emb_score = _cosine_similarity(msg_embedding, skill_emb)
                # Hybrid: blend embedding + keyword, but keyword can override if strong
                confidence = max(emb_score * 0.7 + kw_score * 0.3, kw_score)
            else:
                confidence = kw_score
        else:
            confidence = score_skill_keyword(message, skill)

        if confidence >= CONFIDENCE_THRESHOLD:
            results.append({
                "name": name,
                "confidence": round(confidence, 4),
                "reason": f"embedding: {confidence:.2f}" if (use_embedding and skill.get("embedding")) else "keyword",
                "priority": skill.get("priority", 5),
                "token_cost": skill.get("token_cost_approx", 500),
            })

    # Family boost
    family_hits = {}
    for r in results:
        fam = skills.get(r["name"], {}).get("family")
        if fam:
            family_hits[fam] = family_hits.get(fam, 0) + 1
    for r in results:
        fam = skills.get(r["name"], {}).get("family")
        if fam and family_hits.get(fam, 0) >= 2:
            r["confidence"] = round(min(r["confidence"] * 1.25, 1.0), 4)

    results.sort(key=lambda x: x["confidence"] * x["priority"] / 10, reverse=True)
    results = results[:MAX_SKILLS]

    ts = __import__('datetime').datetime.now().strftime("%H:%M:%S")
    activated = [r["name"] for r in results]
    method = "embedding+translate" if (use_embedding and translation_used) else ("embedding" if use_embedding else "keyword")
    try:
        with open(ACTIVATION_LOG, "a") as lf:
            lf.write(f"[{ts}] [{method}] msglen={len(message)} -> activate={activated} contextual={contextual}\n")
    except:
        pass

    complexity = _classify_complexity(message)
    
    return {
        "activate": results,
        "contextual": contextual,
        "complexity": complexity,
        "detector_version": "2.1",
        "method": method,
        "threshold": CONFIDENCE_THRESHOLD,
        "translated": translation_used,
    }

if __name__ == "__main__":
    message = ""
    if len(sys.argv) > 1:
        message = " ".join(sys.argv[1:])
    else:
        message = sys.stdin.read().strip()

    if not message:
        print(json.dumps({"error": "No message provided"}))
        sys.exit(1)

    result = detect(message)
    print(json.dumps(result, ensure_ascii=False))
