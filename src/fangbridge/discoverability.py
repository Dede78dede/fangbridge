"""Fase82/139 — discoverability equilibrata FangBridge (stdlib, on-demand).

Valore = tool usabile quando serve entro gate duri RAM/schema/token-miss/
quota free/costo pay/classe dati. Catalogo occasionale completo, max 3
suggerimenti, blocked/excluded mai di default, nessuna attivazione residente.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from fangbridge.paths import fangbridge_root

ROOT = fangbridge_root()
CATALOG = ROOT / "config" / "tool-catalog.json"
COMPONENT_STATE = ROOT / "config" / "component-state.json"
CORE = ROOT / "instructions" / "fangbridge-core.md"
MEMORY = ROOT / "memory.md"
STATES = {"live", "shadow", "opt_in", "blocked", "excluded"}
DATA_RANK = {"public": 0, "internal": 1, "secret": 2}
STALE = ("92 MCP", "9 core", "SIMPLE→Ollama", "SIMPLE: Direct answer via Ollama",
         "fang_call", "276 skill", "92 active", "zero_cost_mode: enabled")
_TOKEN = re.compile(r"[a-z0-9_àèéìòù]+")


def load_catalog(path: Path = CATALOG) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "fangbridge.tool-catalog/1":
        raise ValueError("schema tool-catalog non supportato")
    return data


def component_states(path: Path = COMPONENT_STATE) -> dict[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {c["id"]: c["state"] for c in data.get("components", [])}


def intent_route(query: str) -> dict[str, Any]:
    """Stessa route canonica hook/meta-router, dal package."""
    from fangbridge.intent_catalog import classify_route

    result: dict[str, Any] = classify_route(query)
    return result


def _terms(text: str) -> set[str]:
    return {t for t in _TOKEN.findall(text.lower()) if len(t) > 2}


def _score(entry: dict[str, Any], terms: set[str]) -> int:
    tags = {str(t).lower() for t in entry.get("tags", [])}
    ident = _terms(str(entry.get("id", "")).replace("-", " "))
    when = _terms(str(entry.get("when", "")))
    kind = _terms(str(entry.get("kind", "")))
    return (5 * len(terms & tags) + 4 * len(terms & ident)
            + 2 * len(terms & when) + len(terms & kind))


_WEB_KINDS = {"provider", "gateway", "frontend", "agent"}
_WEB_TAGS = {"web", "search", "fetch", "scrape", "provider", "free",
             "arxiv", "exa", "firecrawl", "tavily", "browser"}


def web_egress(entry: dict[str, Any]) -> bool:
    """Egress web/remoto dichiarato da kind/tag/costo, non da description.

    Free-pool/provider/search/browser sono web anche se il comando e' una
    CLI locale: il dato lascia local-host. CLI locali pure restano non-web.
    """
    tags = {str(t).lower() for t in entry.get("tags", [])}
    if entry.get("kind") in _WEB_KINDS:
        return True
    if entry.get("cost") == "free" and tags & _WEB_TAGS:
        return True
    if entry.get("id") in ("native-web-search", "codewhale-web",
                           "playwright-public", "safedep-vet"):
        return True
    return bool(tags & {"web", "fetch", "scrape", "browser"}
                and entry.get("cost") in ("free", "pay"))


def data_allowed(entry: dict[str, Any], data_class: str) -> bool:
    """Predicato classe dati Fase139, direzione esplicita.

    rank(public)=0 < internal=1 < secret=2. Ammesso solo se
    rank(contesto) <= max(rank(data_classes)) e invarianti:
    SECRET => not(web_egress) and cost != free;
    INTERNAL => not(free) and not(public-only).
    """
    if data_class not in DATA_RANK:
        return False
    allowed = [c for c in entry.get("data_classes", []) if c in DATA_RANK]
    if not allowed:
        return False
    if DATA_RANK[data_class] > max(DATA_RANK[c] for c in allowed):
        return False
    if data_class == "secret" and (web_egress(entry)
                                   or entry.get("cost") == "free"):
        return False
    if data_class == "internal" and (entry.get("cost") == "free"
                                     or allowed == ["public"]):
        return False
    return True


def _data_allowed(entry: dict[str, Any], data_class: str) -> bool:
    return data_allowed(entry, data_class)


def search(query: str, *, data_class: str = "internal", limit: int = 3,
           include_blocked: bool = False, allow_heavy: bool = False,
           max_ram_mb: int = 250, max_schema_tokens: int = 3500,
           catalog: dict[str, Any] | None = None,
           candidate_limit: int | None = None) -> list[dict[str, Any]]:
    """Max3 di default; candidate_limit interno per shortlist admitted-first."""
    if data_class not in DATA_RANK:
        raise ValueError(f"data_class non valida: {data_class}")
    limit = max(1, min(int(limit), 3))
    pool = max(limit, min(int(candidate_limit or limit), 50))
    terms = _terms(query)
    if not terms:
        return []
    try:
        terms |= set(intent_route(query)["intents"])
    except Exception:
        pass  # discovery resta disponibile; route() espone errore separato
    entries = (catalog or load_catalog()).get("entries", [])
    scored: list[tuple[int, int, str, dict[str, Any]]] = []
    for entry in entries:
        state = entry.get("state")
        if state == "excluded":
            continue
        if state == "blocked" and not include_blocked:
            continue
        if not _data_allowed(entry, data_class):
            continue
        ram = int(entry.get("ram_mb") or 0)
        schema = int(entry.get("schema_tokens") or 0)
        if not allow_heavy and (ram > max_ram_mb or schema > max_schema_tokens):
            continue
        score = _score(entry, terms)
        if score <= 0:
            continue
        # Preferisci live/opt_in usabili subito, shadow dopo, blocked ultimo;
        # a parita' costo locale/free e RAM/schema minori.
        state_rank = {"live": 0, "opt_in": 1, "shadow": 2, "blocked": 3}.get(state, 4)
        scored.append((-score, state_rank, str(entry.get("id")), entry))
    scored.sort(key=lambda x: (x[0], x[1], int(x[3].get("ram_mb") or 0),
                               int(x[3].get("schema_tokens") or 0), x[2]))
    out = []
    for neg, _, _, entry in scored[:pool]:
        item = dict(entry)
        item["score"] = -neg
        item["degradation"] = degradation(entry)
        out.append(item)
    return out


def degradation(entry: dict[str, Any]) -> str:
    if entry.get("state") == "blocked":
        return "blocked: gate prima, fallback core/CLI leggero"
    if int(entry.get("ram_mb") or 0) > 250:
        return "heavy: solo bisogno reale, chiudi dopo uso"
    if entry.get("cost") == "free":
        return "free quota/429: degrada Flash/rimanda, no retry storm"
    if entry.get("cost") == "pay":
        return "pay: cap miss, reasoning minimo sufficiente"
    return "locale: on-demand, nessun residente"


def routing_advice(data_class: str, task: str = "auto") -> dict[str, Any]:
    if data_class == "secret":
        route = ("deepseek", "deepseek-v4-pro", "low", "secret solo locale/Pro")
    elif data_class == "public" and task in ("auto", "explore", "explore_public"):
        route = ("openrouter/free+free-tier", "free", "low",
                 "public free prima; quota/429 -> Flash/rimanda")
    elif task in ("critical", "review"):
        route = ("deepseek", "deepseek-v4-pro", "high", "critico/review Pro high limitato")
    elif task == "execute":
        route = ("deepseek", "deepseek-v4-pro", "low", "execute Pro low")
    else:
        route = ("deepseek", "deepseek-v4-flash", "low", "internal explore Flash")
    return {"provider": route[0], "model": route[1], "reasoning": route[2],
            "reason": route[3], "phase_miss_cap": 50000,
            "interactive_miss_cap": 20000, "max_results": 3}


def route(query: str, *, data_class: str = "internal", task: str = "auto",
          **kw: Any) -> dict[str, Any]:
    return {"query": query, "data_class": data_class,
            "intent_route": intent_route(query),
            "advice": routing_advice(data_class, task),
            "tools": search(query, data_class=data_class, **kw),
            "skill_command": f'scripts/fang-skill-registry search "{query}"',
            "note": "max3; carica solo scelto; blocked/heavy solo gate esplicito"}


def briefing(root: Path = ROOT) -> str:
    catalog = load_catalog(root / "config" / "tool-catalog.json")
    counts: dict[str, int] = {}
    for e in catalog["entries"]:
        counts[e["state"]] = counts.get(e["state"], 0) + 1
    blocked = ", ".join(e["id"] for e in catalog["entries"]
                        if e["state"] == "blocked")
    text = f"""# FangBridge briefing compatto Fase82
Core-lite live: codebase-memory, Engram slim search/save, fangbridge-contract.
Catalogo occasionale: {len(catalog['entries'])} voci {counts}; stato fonte config/component-state.json.
Scopri max3: scripts/fang-discover route "<bisogno>" --data-class internal
Skill max3: scripts/fang-skill-registry search "<bisogno>"
Routing: public free prima; internal explore Flash; execute Pro low; critical/review Pro high; secret mai free/web.
Budget: cap 50k miss/fase, TUI soft 20k/sessione, wrapper headless duro.
Gate: residente RAM<=250MB/schema<=3500; one-shot lazy RAM dinamica executor; heavy/blocked solo esplicito. Blocked: {blocked}.
Ollama off/tiny mai agente. Shadow/opt-in non live. Pinning esclusa.
"""
    return text[:1400]


def audit(root: Path = ROOT) -> dict[str, Any]:
    findings: list[str] = []
    catalog = load_catalog(root / "config" / "tool-catalog.json")
    states = component_states(root / "config" / "component-state.json")
    ids = [e.get("id") for e in catalog["entries"]]
    if len(ids) != len(set(ids)):
        findings.append("tool-catalog id duplicati")
    for e in catalog["entries"]:
        eid = e.get("id")
        if e.get("state") not in STATES:
            findings.append(f"{eid}: stato non ammesso")
        if eid in states and states[eid] != e.get("state"):
            findings.append(f"{eid}: catalogo {e.get('state')} != component-state {states[eid]}")
        for field in ("when", "command", "data_classes", "cost", "ram_mb",
                      "schema_tokens", "tags", "doc"):
            if field not in e:
                findings.append(f"{eid}: campo {field} assente")
        if not (root / str(e.get("doc", ""))).exists():
            findings.append(f"{eid}: doc assente {e.get('doc')}")
        cmd = str(e.get("command", ""))
        for token in re.findall(r"scripts/[A-Za-z0-9_.-]+", cmd):
            if not (root / token).exists():
                findings.append(f"{eid}: comando assente {token}")
        if e.get("cost") == "free" and "secret" in e.get("data_classes", []):
            findings.append(f"{eid}: free con secret vietato")
        if web_egress(e) and "secret" in e.get("data_classes", []):
            findings.append(f"{eid}: web egress con secret vietato")
    for rel, cap in (("instructions/fangbridge-core.md", 4000),
                     ("memory.md", 2500)):
        p = root / rel
        if not p.exists():
            findings.append(f"{rel} assente")
            continue
        text = p.read_text(encoding="utf-8")
        if len(text) > cap:
            findings.append(f"{rel}: {len(text)} > {cap} char")
        for stale in STALE:
            if stale in text:
                findings.append(f"{rel}: stale {stale!r}")
    return {"entries": len(ids), "states": {s: sum(1 for e in catalog['entries'] if e['state'] == s) for s in sorted(STATES)},
            "findings": findings, "ok": not findings}
