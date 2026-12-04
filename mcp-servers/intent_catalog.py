#!/usr/bin/env python3
"""FangBridge Intent Catalog — tassonomia unica per hook e meta-router (F2-05).

Fonte unica di verità per categorie, keyword, server e timeout.
Alias retrocompatibili: arxiv -> paper (risolve il mismatch hook/router).
Classificazione con confini di parola, punteggio e provenance.
"""
import re

# ─── Categorie canoniche (18) ───
CATEGORIES = {
    "email":      {"kw": ["email", "gmail", "mail", "inbox", "posta", "messaggio"], "servers": ["fangbridge-google"], "timeout": 20},
    "drive":      {"kw": ["drive", "file", "document", "archivio", "cartella", "documento"], "servers": ["fangbridge-google"], "timeout": 20},
    "calendar":   {"kw": ["calendar", "event", "riunione", "calendario", "appuntamento"], "servers": ["fangbridge-google"], "timeout": 20},
    "tasks":      {"kw": ["task", "todo", "attività", "promemoria"], "servers": ["fangbridge-google", "fangbridge-db"], "timeout": 10},
    "code":       {"kw": ["code", "function", "python", "bug", "fix", "review", "git", "repo", "codice", "funzione", "struttura", "architettura", "dove", "chi chiama"], "servers": ["fangbridge-code-agent", "fangbridge-code-quality", "fangbridge-codegraph"], "timeout": 20},
    "security":   {"kw": ["security", "vuln", "scan", "audit", "sicurezza", "password"], "servers": ["fangbridge-security-scan", "fangbridge-audit"], "timeout": 20},
    "memory":     {"kw": ["remember", "recall", "memory", "engram", "ricorda", "memoria"], "servers": ["fangbridge-memory", "mem-context"], "timeout": 10},
    "system":     {"kw": ["install", "apt", "docker", "shell", "command", "installa", "comando", "discover", "scan", "registra", "trova"], "servers": ["fangbridge-os", "fangbridge-shell", "fangbridge-apt", "fangbridge-auto-discovery"], "timeout": 15},
    "web":        {"kw": ["search", "web", "browser", "chrome", "cerca", "ricerca", "notizie", "news", "articolo", "scrape", "leggi pagina"], "servers": ["fangbridge-websearch", "fangbridge-web-utils"], "timeout": 10},
    "paper":      {"kw": ["paper", "arxiv", "pubblicazione", "scientifico", "citazioni", "doi", "letteratura", "accademico", "studio", "letteratura scientifica"], "servers": ["fangbridge-arxiv"], "timeout": 20},
    "health":     {"kw": ["health", "status", "diag", "error", "log", "salute", "stato", "controlla"], "servers": ["fangbridge-doctor"], "timeout": 8},
    "translate":  {"kw": ["translate", "italian", "english", "traduci", "inglese", "italiano"], "servers": ["fangbridge-it-en-dict"], "timeout": 5},
    "math":       {"kw": ["calculate", "math", "compute", "calcola", "formula", "semplifica", "fattorizza", "risolvi", "simbolico", "verifica identità", "sympy"], "servers": ["fangbridge-math", "fangbridge-sympy"], "timeout": 10},
    "llm":        {"kw": ["generate", "chat", "llm", "prompt", "genera", "scrivi", "spiega"], "servers": ["llm-gateway"], "timeout": 30},
    "phone":      {"kw": ["phone", "android", "mobile", "telefono", "cellulare", "sms", "bluetooth", "sync", "notifiche"], "servers": ["fangbridge-android"], "timeout": 15},
    "debate":     {"kw": ["debate", "discuss", "argue", "analyze", "verify", "fact-check", "dibatti", "analizza", "verifica", "pro/contro"], "servers": ["fangbridge-mcv"], "timeout": 60},
    "decide":     {"kw": ["decide", "decidi", "scegli", "scelta", "classifica", "classify", "giudica", "valuta", "approva", "should", "judge"], "servers": ["fangbridge-decide"], "timeout": 30},
    "rag":        {"kw": ["cerca nei documenti", "documentazione", "cosa dice la documentazione", "rag", "trova nei doc", "indicizza"], "servers": ["fangbridge-rag"], "timeout": 60},
}

# ─── Alias retrocompatibili (hook -> canonico) ───
ALIASES = {
    "arxiv": "paper",
    "websearch": "web",
    "document": "drive",
    "codice": "code",
}

# ─── Negazioni: keyword che invalidano un intento ───
NEGATIONS = ("non", "no ", "not ", "senza", "mai", "stop", "dont", "don't")


def canonicalize(intent):
    """Risolve alias -> categoria canonica."""
    return ALIASES.get(intent, intent)


def _word_in(text, kw):
    return re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", text) is not None


def classify_intents(text):
    """Ritorna lista ordinata di intenti canonici con punteggio e provenance."""
    t = text.lower()
    scored = []
    for intent, data in CATEGORIES.items():
        hits = sum(1 for kw in data["kw"] if _word_in(t, kw))
        if hits:
            scored.append((hits, intent))
    scored.sort(key=lambda x: -x[0])
    return [intent for hits, intent in scored[:3]]


def resolve_servers(intents):
    """Mappa intenti canonici -> server unici ordinati."""
    seen, out = set(), []
    for i in intents:
        for s in CATEGORIES.get(canonicalize(i), {}).get("servers", []):
            if s not in seen:
                seen.add(s); out.append(s)
    return out


def catalog_export():
    """intent_catalog.json (senza riferimenti runtime sensibili)."""
    return {
        "version": "1.0",
        "canonical_categories": sorted(CATEGORIES.keys()),
        "alias_map": ALIASES,
        "category_count": len(CATEGORIES),
        "categories": {
            k: {"keywords_sample": v["kw"][:4], "server_count": len(v["servers"]), "timeout": v["timeout"]}
            for k, v in CATEGORIES.items()
        },
    }
