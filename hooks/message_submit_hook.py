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
import importlib
import json
import os
import re
import sqlite3
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
MEMORY_DB = os.path.join(DATA, "memory.db")
HEALTH = os.path.join(DATA, "server_health.json")
ERRORS_LOG = os.path.join(ROOT, "logs/errors.jsonl")  # writer: error_analyzer
ERRORS = os.path.join(DATA, "errors.jsonl")  # legacy fallback
ROUTE_OUT = os.path.join(DATA, "fangbridge_route_precomputed.json")
SKILL_OUT = os.path.join(DATA, "fangbridge_skill_slice.json")
SKILL_REG = os.path.join(DATA, "skill_registry.json")
RAG_PRELOAD = os.path.join(DATA, "rag_preload.json")

# ═══ INTENT: catalogo unico vNext R3, nessuna tassonomia locale ═══
sys.path.insert(0, os.path.join(ROOT, "mcp-servers"))
from intent_catalog import CATEGORIES as INTENT_CATEGORIES
from intent_catalog import classify_route as _classify_route
from intent_catalog import canonicalize as _catalog_canonicalize


def classify_route(text):
    return _classify_route(text, limit=3)


def classify_intents(text):
    return classify_route(text)["intents"]


# ═══ RULES (SQLite diretto, P2) ═══
def load_rules(intents):
    try:
        sys.path.insert(0, os.path.join(ROOT, "src"))
        from fangbridge.hook_runtime import sqlite_ro
        c = sqlite_ro(MEMORY_DB, timeout=2)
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
        sys.path.insert(0, os.path.join(ROOT, "src"))
        from fangbridge.hook_runtime import sqlite_ro
        c = sqlite_ro(MEMORY_DB, timeout=2)
        if words:
            try:
                match = " OR ".join(words)
                # External-content FTS (Fase 33) indexes soft-deleted
                # rows too: filter them out with the JOIN.
                rows = c.execute(
                    "SELECT m.content FROM memories_fts f "
                    "JOIN memories m ON m.id = f.id "
                    "WHERE memories_fts MATCH ? AND m.deleted = 0 LIMIT 3",
                    (match,),
                ).fetchall()
            except Exception:
                rows = []
        if not rows:
            for w in words[:4]:
                rows += c.execute(
                    "SELECT content FROM memories WHERE deleted = 0 "
                    "AND content LIKE ? ESCAPE '\\' LIMIT 2",
                    ("%" + w.replace("\\", "\\\\").replace("%", "\\%")
                     .replace("_", "\\_") + "%",),
                ).fetchall()
        c.close()
    except Exception:
        return []
    return [r[0][:140] for r in rows[:3]]


def _intent_memory_query(msg, intents):
    keywords = (
        keyword
        for intent in intents
        for keyword in INTENT_CATEGORIES.get(
            _catalog_canonicalize(intent), {}
        ).get("kw", [])
    )
    return msg + " " + " ".join(keywords)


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
    sys.path.insert(0, os.path.join(ROOT, "src"))
    from fangbridge.hook_runtime import tail_jsonl
    for p in (ERRORS_LOG, ERRORS):
        out = tail_jsonl(p, max_lines=3)  # bounded tail, never whole log
        if out:
            return out
    return []


# ═══ TRANSLATION (dizionario in-memory, zero spawn) ═══
_IT_EN = None


def _load_dict():
    global _IT_EN
    if _IT_EN is not None:
        return _IT_EN
    try:
        sys.path.insert(0, os.path.join(ROOT, "mcp-servers"))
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
    # Word-boundary match only: never translate substrings inside words
    # (the old substring scan turned "lavoriamo" into "the v or r the to m or").
    # Longest keys first so multi-word phrases win over single words.
    keys = sorted(d, key=len, reverse=True)
    pattern = re.compile(
        r"\b(" + "|".join(re.escape(k) for k in keys) + r")\b",
        re.IGNORECASE,
    )
    translated = pattern.sub(lambda m: d[m.group(1).lower()], tl)
    if translated == tl:
        return {}
    return {"original": text[:80], "translated": translated[:160]}


# ═══ P0/P1: route + skill slice (mantengono vivo il routing pre-risolto) ═══
def write_route(route):
    """Pre-route versionata/atomica; meta-router la rifiuta se stale."""
    if isinstance(route, list):  # compat chiamanti legacy/test
        route = {"intents": route, "servers": []}
    intents = route.get("intents", [])
    if not intents:
        return
    data = {"ts": time.time(), "intents": intents,
            "servers": route.get("servers", []),
            "catalog_version": route.get("catalog_version"),
            "confidence": route.get("confidence"),
            "ambiguous": route.get("ambiguous"),
            "fresh_secs": 30}
    sys.path.insert(0, os.path.join(ROOT, "src"))
    from fangbridge.hook_runtime import atomic_write_json
    atomic_write_json(ROUTE_OUT, data)


def write_skill_slice(intents):
    if not intents:
        return
    try:
        with open(SKILL_REG) as f:
            reg = json.load(f).get("skills", {})
        kws = [k for i in intents for k in INTENT_CATEGORIES.get(i, {}).get("kw", [])]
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
        sys.path.insert(0, os.path.join(ROOT, "src"))
        from fangbridge.hook_runtime import atomic_write_json
        atomic_write_json(SKILL_OUT, data)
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


def discover_block(text):
    """Fase137: shortlist lazy-executor shadow ammessa max3, ~700 char.

    Solo componenti che admission deterministica ammette davvero
    (allowlist CLI one-shot); shadow/blocked/MCP-profilo non vengono
    suggeriti come eseguibili. Fallback Fase82 discover se import fallisce.
    """
    try:
        sys.path.insert(0, os.path.join(ROOT, "src"))
        from fangbridge.lazy_executor import shortlist
        result = shortlist(text, data_class="internal", limit=3)
        admitted = [i for i in result.get("admitted", [])
                    if (i.get("score") or 0) >= 5]
        if not admitted:
            # Solo ricerca pubblica esplicita: comando etichettato public,
            # mai se prompt dichiara internal/secret/privato.
            low = text.lower()
            if (any(k in low for k in ("arxiv", "paper", "web", "internet",
                                       "ricerca online"))
                    and not any(k in low for k in ("secret", "segreto",
                                                   "internal", "privato",
                                                   "password", "token"))):
                result = shortlist(text, data_class="public", limit=3)
                admitted = [i for i in result.get("admitted", [])
                            if (i.get("score") or 0) >= 5]
        if not admitted:
            return ""
        lines = ["[FangBridge lazy-executor shadow max3]"]
        for i in admitted[:3]:
            lines.append(f"- {i['id']} [{i['state']} RAM{i['ram_mb']}MB] "
                         f"{i['command']}")
        return "\n".join(lines)[:700]
    except Exception:
        pass
    try:
        sys.path.insert(0, os.path.join(ROOT, "src"))
        from fangbridge.discoverability import search
        hits = [h for h in search(text, data_class="internal", limit=3)
                if h.get("score", 0) >= 5]
    except Exception:
        return ""
    if not hits:
        return ""
    lines = ["[FangBridge discover max3]"]
    for h in hits:
        lines.append(f"- {h['id']} [{h['state']}/{h['cost']} RAM{h['ram_mb']}MB] {h['command']}")
    return "\n".join(lines)[:700]


def atlas_block(text):
    try:
        sys.path.insert(0, os.path.join(ROOT, "src"))
        from fangbridge.capability_atlas import hook_block
        return hook_block(text)
    except Exception:
        return ""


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
    return _catalog_canonicalize(i)


def main():
    try:
        sys.path.insert(0, os.path.join(ROOT, "src"))
        from fangbridge.hook_runtime import read_stdin_json, resource_snapshot
        payload = read_stdin_json()
        text = payload.get("text", "")
        if not isinstance(text, str) or len(text) < 4:
            sys.exit(0)
        text = text[:20000]
        t0 = time.monotonic()
        route = classify_route(text)
        intents = route["intents"]
        if time.monotonic() - t0 > 2.0:
            sys.exit(0)
        write_route(route)
        write_skill_slice(intents)
        block = (atlas_block(text) or discover_block(text))[:900] \
            if time.monotonic() - t0 <= 2.0 else ""
        snap = resource_snapshot()
        ram = ("[FangBridge: RAM bassa: %d MB disponibili]"
               % snap["memavailable_mb"]) if snap.get("ram_low") else ""
        if not block and not ram:
            sys.exit(0)
        if ram:
            block = (ram + "\n" + block) if block else ram
        print(json.dumps({"text": text + "\n\n" + block}))
    except SystemExit:
        raise
    except Exception:
        pass  # fail-open: hook must never block operator
    sys.exit(0)


if __name__ == "__main__":
    main()
