#!/usr/bin/env python3
"""FangBridge Intent Catalog canonico package (P2 Fase146).

Modulo importabile da wheel e deployment personale; lo shim
mcp-servers/intent_catalog.py conserva il contratto hook/meta-router.

Fonte unica di verità per categorie, keyword, server e timeout.
Alias retrocompatibili: arxiv -> paper (risolve il mismatch hook/router).
Classificazione con confini di parola, punteggio e provenance.
"""
import hashlib
import json
import re
from typing import Any

# ─── Categorie canoniche (18) ───
CATEGORIES: dict[str, dict[str, Any]] = {
    "email":      {"kw": ["email", "gmail", "mail", "inbox", "posta", "messaggio", "messaggio email"], "servers": ["fangbridge-google"], "timeout": 20},
    "drive":      {"kw": ["drive", "file", "document", "archivio", "cartella", "documento", "file google", "foglio", "sheet"], "servers": ["fangbridge-google"], "timeout": 20},
    "calendar":   {"kw": ["calendar", "event", "riunione", "calendario", "appuntamento", "evento"], "servers": ["fangbridge-google"], "timeout": 20},
    "tasks":      {"kw": ["task", "todo", "attività", "promemoria"], "servers": ["fangbridge-google", "fangbridge-db"], "timeout": 10},
    "code":       {"kw": ["code", "function", "python", "bug", "fix", "review", "git", "repo", "codice", "funzione", "struttura", "architettura", "dove", "chi chiama", "refactor", "gateway", "script", "test", "commit"], "servers": ["fangbridge-code-agent", "fangbridge-code-quality", "fangbridge-codegraph"], "timeout": 20},
    "security":   {"kw": ["security", "vuln", "scan", "audit", "sicurezza", "password", "vulnerabilit", "secret", "chiave", "exploit", "cve", "hacker"], "servers": ["fangbridge-security-scan", "fangbridge-audit"], "timeout": 20},
    "memory":     {"kw": ["remember", "recall", "memory", "engram", "ricorda", "memoria", "dimentica", "memorizza"], "servers": ["fangbridge-memory", "mem-context"], "timeout": 10},
    "system":     {"kw": ["install", "apt", "docker", "shell", "command", "installa", "comando", "discover", "scan", "registra", "trova", "sistema", "cpu", "ram", "disco", "processo", "aggiorna", "servizio", "porta"], "servers": ["fangbridge-os", "fangbridge-shell", "fangbridge-apt", "fangbridge-auto-discovery"], "timeout": 15},
    "web":        {"kw": ["search", "web", "browser", "chrome", "cerca", "ricerca", "notizie", "news", "articolo", "scrape", "leggi pagina", "internet"], "servers": ["fangbridge-websearch", "fangbridge-web-utils"], "timeout": 10},
    "paper":      {"kw": ["paper", "arxiv", "pubblicazione", "scientifico", "citazioni", "doi", "letteratura", "accademico", "studio", "letteratura scientifica", "ricerca scientifica", "articolo scientifico"], "servers": ["fangbridge-arxiv"], "timeout": 20},
    "health":     {"kw": ["health", "status", "diag", "error", "log", "salute", "stato", "controlla"], "servers": ["fangbridge-doctor"], "timeout": 8},
    "translate":  {"kw": ["translate", "italian", "english", "traduci", "inglese", "italiano", "traduzione", "traduci in", "in inglese", "in italiano"], "servers": ["fangbridge-it-en-dict"], "timeout": 5},
    "math":       {"kw": ["calculate", "math", "compute", "calcola", "formula", "semplifica", "fattorizza", "risolvi", "simbolico", "verifica identità", "sympy", "equazione", "integrale", "matematica", "derivata"], "servers": ["fangbridge-math", "fangbridge-sympy"], "timeout": 10},
    "llm":        {"kw": ["generate", "chat", "llm", "prompt", "genera", "scrivi", "spiega"], "servers": ["llm-gateway"], "timeout": 30},
    "phone":      {"kw": ["phone", "android", "mobile", "telefono", "cellulare", "sms", "bluetooth", "sync", "notifiche", "schermo", "whatsapp"], "servers": ["fangbridge-android"], "timeout": 15},
    "debate":     {"kw": ["debate", "discuss", "argue", "analyze", "verify", "fact-check", "dibatti", "analizza", "verifica", "pro/contro", "confronta"], "servers": ["fangbridge-mcv"], "timeout": 60},
    "decide":     {"kw": ["decide", "decidi", "scegli", "scelta", "classifica", "classify", "giudica", "valuta", "approva", "should", "judge", "dovrei", "consigli"], "servers": ["fangbridge-decide"], "timeout": 30},
    "rag":        {"kw": ["cerca nei documenti", "documentazione", "cosa dice la documentazione", "rag", "trova nei doc", "indicizza"], "servers": ["fangbridge-rag"], "timeout": 60},
}

# ─── Alias retrocompatibili (hook -> canonico) ───
ALIASES: dict[str, str] = {
    "arxiv": "paper",
    "websearch": "web",
    "document": "drive",
    "codice": "code",
}

# ─── Negazioni: keyword che invalidano un intento ───
NEGATIONS = ("non", "no ", "not ", "senza", "mai", "stop", "dont", "don't")


def canonicalize(intent: str) -> str:
    """Risolve alias -> categoria canonica."""
    return ALIASES.get(intent, intent)


def catalog_version() -> str:
    """Versione derivata dal contenuto canonico, mai hardcoded."""
    payload = {"categories": CATEGORIES, "aliases": ALIASES,
               "negations": NEGATIONS, "algorithm": "intent-route/1"}
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(raw).hexdigest()[:16]


def _occurrences(text: str, kw: str) -> list[re.Match[str]]:
    return list(re.finditer(r"(?<![a-z0-9àèéìòù])" + re.escape(kw) +
                            r"(?![a-z0-9àèéìòù])", text))


def _word_in(text: str, kw: str) -> bool:
    return bool(_occurrences(text, kw))


def _negated(text: str, start: int) -> bool:
    """Negazione nella stessa clausola, entro 4 token prima del match."""
    clause = re.split(r"[.;:!?]", text[:start])[-1]
    # Una congiunzione avversativa chiude lo scope: "non email, ma paper".
    clause = re.split(r"\b(?:ma|però|invece|but|instead)\b", clause)[-1]
    tokens = re.findall(r"[a-zàèéìòù']+", clause)
    window = tokens[-4:]
    neg = {n.strip() for n in NEGATIONS}
    return any(t in neg for t in window)


def classify_route(text: object, limit: int = 3) -> dict[str, Any]:
    """Route canonica pura: intent, score/confidence, match, negazioni.

    La classificazione semantica non decide security class: policy/dispatch
    restano gate separati. No-match/low-confidence degrada a safe-read.
    """
    t = str(text or "").lower()
    rows: list[dict[str, Any]] = []
    for intent, data in CATEGORIES.items():
        matched, negated, score = [], [], 0
        for kw in data["kw"]:
            occ = _occurrences(t, kw)
            if not occ:
                continue
            if all(_negated(t, m.start()) for m in occ):
                negated.append(kw)
            else:
                matched.append(kw)
                score += 1 + kw.count(" ")
        if matched:
            rows.append({"intent": intent, "score": score,
                         "matched_keywords": matched,
                         "negated_keywords": negated})
        elif negated:
            rows.append({"intent": intent, "score": 0,
                         "matched_keywords": [],
                         "negated_keywords": negated})
    active = [r for r in rows if r["score"] > 0]
    active.sort(key=lambda r: (-r["score"], r["intent"]))
    total = sum(r["score"] for r in active)
    for r in active:
        r["confidence"] = round(r["score"] / total, 4) if total else 0.0
    top = active[0]["score"] if active else 0
    second = active[1]["score"] if len(active) > 1 else 0
    ambiguous = bool(second and second >= top * 0.8)
    confidence = active[0]["confidence"] if active else 0.0
    low = not active or confidence < 0.5
    intents = [r["intent"] for r in active[:max(1, min(int(limit), 3))]]
    return {
        "schema": "fangbridge.intent-route/1",
        "catalog_version": catalog_version(),
        "intents": intents,
        "routes": active[:max(1, min(int(limit), 3))],
        "negated_intents": sorted(r["intent"] for r in rows
                                  if r["score"] == 0 and r["negated_keywords"]),
        "confidence": confidence,
        "ambiguous": ambiguous,
        "low_confidence": low,
        "fallback": "safe-read" if low else None,
        "reason": ("no-match" if not active else
                   "ambiguous-top-intents" if ambiguous else
                   "keyword-score"),
        "servers": resolve_servers(intents),
        "provenance": "fangbridge.intent_catalog:classify_route",
    }


def classify_intents(text: object) -> list[str]:
    """Compat: soli intent canonici dalla route unica."""
    intents: list[str] = classify_route(text)["intents"]
    return intents


def resolve_servers(intents: list[str]) -> list[str]:
    """Mappa intenti canonici -> server unici ordinati."""
    seen: set[str] = set()
    out: list[str] = []
    for i in intents:
        for s in CATEGORIES.get(canonicalize(i), {}).get("servers", []):
            if s not in seen:
                seen.add(s); out.append(s)
    return out


def catalog_export() -> dict[str, Any]:
    """Export versionato senza riferimenti runtime sensibili."""
    return {
        "version": catalog_version(),
        "schema": "fangbridge.intent-route/1",
        "canonical_categories": sorted(CATEGORIES.keys()),
        "alias_map": ALIASES,
        "category_count": len(CATEGORIES),
        "categories": {
            k: {"keywords_sample": v["kw"][:4], "server_count": len(v["servers"]), "timeout": v["timeout"]}
            for k, v in CATEGORIES.items()
        },
    }
