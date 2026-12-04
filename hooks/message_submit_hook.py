#!/usr/bin/env python3
"""FangBridge Fix A v2 — message_submit steering hook, INLINE (zero subprocess).

Perché v2: la v1 spawnava `python3 fangbridge_precompute.py` che a sua volta
spawnava altri subprocess (memory server, dict server). Su N4200 lo spawn
annidato bloccava l'UI fino a 12s (timeout). v2 fa tutto inline in un solo
processo: intenzioni keyword puro Python, memoria via SQLite diretto su
memory.db, health/errors da file locali, traduzione da dizionario in-memory.
Scrive comunque route+skill slice (P0/P1 del Meta-Router) per non degradare
il routing pre-risolto.

Steering contract (CodeWhale HOOKS.md):
  - exit 0 + {"text": "..."} su stdout -> testo sostituito
  - exit 0 + stdout vuoto              -> testo invariato
  - ogni errore -> exit 0 vuoto (fail-open, mai bloccare l'utente)
"""
import json, os, sys, time, sqlite3, re, importlib

DATA = os.path.expanduser("~/.deepseek/data")
MEMORY_DB = os.path.join(DATA, "memory.db")
HEALTH = os.path.join(DATA, "server_health.json")
ERRORS_LOG = os.path.expanduser("~/.deepseek/logs/errors.jsonl")  # writer: error_analyzer
ERRORS = os.path.join(DATA, "errors.jsonl")  # legacy fallback
ROUTE_OUT = os.path.join(DATA, "fangbridge_route_precomputed.json")
SKILL_OUT = os.path.join(DATA, "fangbridge_skill_slice.json")
SKILL_REG = os.path.join(DATA, "skill_registry.json")
RAG_PRELOAD = os.path.join(DATA, "rag_preload.json")

# ═══ INTENT CLASSIFICATION (keyword, puro Python, <5ms) ═══
CATEGORIES = {
    "email":    ["email", "gmail", "posta", "mail", "inbox", "messaggio email"],
    "drive":    ["drive", "documento", "file google", "foglio", "sheet"],
    "calendar": ["calendar", "calendario", "appuntamento", "evento", "riunione"],
    "code":     ["codice", "code", "python", "bug", "fix", "refactor", "gateway",
                 "script", "funzione", "test", "review", "commit", "git"],
    "security": ["sicurezza", "vuln", "vulnerabilit", "audit", "secret", "chiave",
                 "password", "exploit", "cve", "hacker"],
    "memory":   ["ricorda", "memoria", "dimentica", "memorizza", "engram"],
    "system":   ["sistema", "cpu", "ram", "disco", "processo", "install", "apt",
                 "aggiorna", "shell", "comando", "servizio", "porta"],
    "web":      ["cerca", "web", "browser", "chrome", "notizie", "news", "articolo",
                 "scrape", "internet"],
    "translate":["traduci", "traduzione", "traduci in", "in inglese", "in italiano",
                 "translate"],
    "phone":    ["telefono", "android", "sms", "notifiche", "schermo", "bluetooth",
                 "whatsapp"],
    "decide":   ["decidi", "scegli", "scelta", "classifica", "valuta", "giudica",
                 "dovrei", "consigli"],
    "debate":   ["debate", "dibatti", "analizza", "verifica", "fact-check",
                 "pro/contro", "confronta"],
    "math":     ["calcola", "risolvi", "equazione", "integrale", "semplifica",
                 "matematica", "derivata", "fattorizza"],
    "arxiv":    ["paper", "pubblicazione", "ricerca scientifica", "arxiv", "articolo scientifico"],
}

INTENT_SERVERS = {
    "email": ["fangbridge-google"], "drive": ["fangbridge-google"],
    "calendar": ["fangbridge-google"],
    "code": ["fangbridge-code-agent", "fangbridge-code-quality", "fangbridge-codegraph"],
    "security": ["fangbridge-security-scan", "fangbridge-audit"],
    "memory": ["fangbridge-memory", "mem-context"],
    "system": ["fangbridge-os", "fangbridge-shell", "fangbridge-apt"],
    "web": ["fangbridge-websearch", "fangbridge-web-utils"],
    "translate": ["fangbridge-it-en-dict"],
    "phone": ["fangbridge-android"],
    "decide": ["fangbridge-decide"], "debate": ["fangbridge-mcv"],
    "math": ["fangbridge-sympy"], "arxiv": ["fangbridge-arxiv"],
}

INTENT_MEMORY_KW = {
    "code": "bug fix refactor gateway", "security": "vuln audit secret key",
    "translate": "traduzione dizionario", "system": "cpu ram disco processo",
    "web": "ricerca web notizie", "phone": "telefono sms android",
    "math": "calcolo equazione", "arxiv": "paper ricerca",
}


def _word_in(text, kw):
    """kw come parola intera (evita match parziali tipo 'mail' in 'gmail')."""
    return re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", text) is not None


def classify_intents(text):
    t = text.lower()
    found = []
    for intent, kws in CATEGORIES.items():
        if any(_word_in(t, kw) for kw in kws):
            found.append(intent)
    return found[:2] or []


# ═══ RULES (SQLite diretto, P2) ═══
def load_rules(intents):
    try:
        c = sqlite3.connect(MEMORY_DB, timeout=2)
        rows = c.execute(
            "SELECT priority, category, rule FROM rules WHERE enabled=1"
        ).fetchall()
        c.close()
    except Exception:
        return []
    out = []
    for prio, cat, rule in rows:
        if prio == "P0":
            out.append({"priority": prio, "category": cat, "rule": rule})
        elif prio == "P1" and cat in intents:
            out.append({"priority": prio, "category": cat, "rule": rule})
    return out[:4]


# ═══ MEMORY (SQLite diretto, niente subprocess) ═══
def search_memory(text, intents):
    q = _intent_memory_query(text, intents)
    words = [w for w in re.findall(r"[a-z0-9]{3,}", q.lower())][:8]
    rows = []
    try:
        c = sqlite3.connect(MEMORY_DB, timeout=2)
        if words:
            try:
                match = " OR ".join(words)
                rows = c.execute(
                    "SELECT content FROM memories_fts WHERE memories_fts MATCH ? LIMIT 3",
                    (match,),
                ).fetchall()
            except Exception:
                rows = []
        if not rows:
            for w in words[:4]:
                rows += c.execute(
                    "SELECT content FROM memories WHERE content LIKE ? LIMIT 2",
                    ("%" + w + "%",),
                ).fetchall()
        c.close()
    except Exception:
        return []
    return [r[0][:140] for r in rows[:3]]


def _intent_memory_query(msg, intents):
    kw = " ".join(INTENT_MEMORY_KW.get(i, "") for i in intents)
    return msg + " " + kw


# ═══ HEALTH (file locale) ═══
def health_failing():
    try:
        with open(HEALTH) as f:
            servers = json.load(f).get("servers", {})
    except Exception:
        return []
    now = time.time()
    return [
        name for name, e in servers.items()
        if e.get("consecutive_failures", 0) >= 3 and now - e.get("last_time", 0) < 7200
    ][:3]


# ═══ ERRORS (file locale) ═══
def recent_errors():
    """F3-03: legge prima il writer canonico (logs), poi il path legacy (data)."""
    for p in (ERRORS_LOG, ERRORS):
        try:
            lines = open(p).read().strip().splitlines()[-3:]
            out = [json.loads(l) for l in lines if l.strip()]
            if out:
                return out
        except Exception:
            continue
    return []


# ═══ TRANSLATION (dizionario in-memory, zero spawn) ═══
_IT_EN = None


def _load_dict():
    global _IT_EN
    if _IT_EN is not None:
        return _IT_EN
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        mod = importlib.import_module("fangbridge_it_en_dict")
        _IT_EN = getattr(mod, "IT_EN", {}) or {}
    except Exception:
        _IT_EN = {}
    return _IT_EN


def translate(text):
    d = _load_dict()
    if not d or len(text) > 400:
        return {}
    tl = text.lower()
    hits, consumed = [], set()
    for key in sorted(d, key=len, reverse=True):
        if key not in tl:
            continue
        start = 0
        while True:
            i = tl.find(key, start)
            if i < 0:
                break
            j = i + len(key)
            if not any(a <= i < b for a, b in consumed):
                hits.append((i, j, d[key]))
                consumed.add((i, j))
            start = j
    if not hits:
        return {}
    hits.sort()
    parts, last = [], 0
    for i, j, val in hits:
        if i > last:
            parts.append(tl[last:i])
        parts.append(val)
        last = j
    if last < len(tl):
        parts.append(tl[last:])
    return {"original": text[:80], "translated": " ".join(parts)[:160]}


# ═══ P0/P1: route + skill slice (mantengono vivo il routing pre-risolto) ═══
def write_route(intents):
    if not intents:
        return
    servers = []
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from intent_catalog import resolve_servers as _rs
        for i in intents:
            servers += _rs([i])
    except Exception:
        for i in intents:
            servers += INTENT_SERVERS.get(i, [])
    route = {"ts": time.time(), "intents": intents,
             "servers": list(dict.fromkeys(servers)), "fresh_secs": 30}
    try:
        with open(ROUTE_OUT, "w") as f:
            json.dump(route, f, ensure_ascii=False)
    except Exception:
        pass


def write_skill_slice(intents):
    if not intents:
        return
    try:
        with open(SKILL_REG) as f:
            reg = json.load(f).get("skills", {})
        kws = [k for i in intents for k in CATEGORIES.get(i, [])]
        scored = []
        for name, s in reg.items():
            hay = (name + " " + " ".join(s.get("triggers", [])) + " "
                   + s.get("description", "")).lower()
            hits = sum(1 for k in kws if k and k.lower() in hay)
            if hits:
                scored.append((hits, name))
        scored.sort(key=lambda x: -x[0])
        data = {"ts": time.time(), "intents": intents,
                "skills": [{"name": n} for _, n in scored[:5]]}
        with open(SKILL_OUT, "w") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


# ═══ P3: RAG PRELOAD CONSUMER (inline, zero subprocess) ═══
def rag_preload(intents, max_age_s=600, max_results=2):
    """Legge rag_preload.json (scritto dal turn_end hook) e ritorna la slice
    pertinente agli intenti correnti. File locale, nessuno spawn."""
    if not intents:
        return []
    try:
        with open(RAG_PRELOAD) as f:
            data = json.load(f)
        if time.time() - data.get("ts", 0) > max_age_s:
            return []
        if not (set(data.get("intents", [])) & set(intents)):
            return []
        out = []
        for r in data.get("results", []):
            out.append("- %s: %s" % (r.get("source", "?"),
                                     str(r.get("text", ""))[:160]))
            if len(out) >= max_results:
                break
        return out
    except Exception:
        return []


# ═══ RENDER + WATCHDOG (invariati dalla v1) ═══
def render_block(intents, rules, memory, translation, failing, errors, rag=None):
    lines = []
    if intents:
        lines.append(f"[FangBridge: intent {','.join(intents)}]")
    if rules:
        rparts = [f"{r['priority']}:{str(r['rule'])[:60]}" for r in rules[:3]]
        lines.append("[FangBridge: regole] " + " | ".join(rparts))
    if memory:
        lines.append("[FangBridge: memoria correlata]")
        for m in memory[:3]:
            lines.append("  - " + str(m)[:140])
    if translation:
        lines.append("[FangBridge: traduzione] %s -> %s"
                     % (translation.get("original", "")[:60],
                        translation.get("translated", "")[:140]))
    if failing:
        lines.append("[FangBridge: server degradati: %s]" % ", ".join(failing[:2]))
    if rag:
        lines.append("[FangBridge: RAG preload]")
        lines.extend(rag)
    if errors:
        e = errors[0]
        fix = (e.get("suggested_fix") or "").strip()
        base = "[FangBridge: ultimo errore] %s: %s" % (e.get("server", "?"), e.get("category", "?"))
        lines.append(base + ((" → fix: " + fix[:70]) if fix else ""))
    return "\n".join(lines) if lines else ""


def ram_warning():
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable"):
                    mb = int(line.split()[1]) // 1024
                    return "[FangBridge: RAM bassa: %d MB disponibili]" % mb if mb < 300 else ""
    except Exception:
        return ""
    return ""


def _canonicalize(i):
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from intent_catalog import canonicalize
        return canonicalize(i)
    except Exception:
        return i


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)

    text = (payload or {}).get("text", "")
    if not text or len(text) < 4:
        sys.exit(0)

    t0 = time.time()
    intents = [_canonicalize(i) for i in classify_intents(text)]
    rules = load_rules(intents) if intents else []
    memory = search_memory(text, intents)
    translation = translate(text)
    rag = rag_preload(intents)
    failing = health_failing()
    errors = recent_errors()
    if time.time() - t0 > 5.0:
        # troppo lento (paranoia): niente iniezione, mai bloccare l'utente
        sys.exit(0)

    # P0/P1: mantieni vivi route pre-risolto e skill slice (scritture best-effort)
    write_route(intents)
    write_skill_slice(intents)

    block = render_block(intents, rules, memory, translation, failing, errors, rag)
    ram = ram_warning()
    if not block and not ram:
        sys.exit(0)
    if ram:
        block = (ram + "\n" + block) if block else ram

    print(json.dumps({"text": text + "\n\n" + block}))
    sys.exit(0)


if __name__ == "__main__":
    main()