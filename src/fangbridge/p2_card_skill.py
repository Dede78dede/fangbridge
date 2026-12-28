"""Fase182 P2 — card v2 + skill precision/conflict (shadow).

Atlas resta canonica, meta-router MCP shadow: nessuna promozione default.
Card v2 compatta on-demand: esempi/anti-uso/failure/fallback/p95/decay/
definition-hash/protocol/profile. p95 solo da outcome reali n>=10,
altrimenti UNKNOWN dichiarato. Skill: una sola, conflitti escalati.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "config" / "p2-selection-dataset.json"
OUTCOME_DB = Path.home() / ".local/state/fangbridge/outcome-ab.sqlite3"
FREQUENT = (
    "capability-atlas", "metarouter-mcp", "gateway-patterns",
    "wolfram-public", "sympy-local", "axle-lean", "skill-registry",
    "cohesion-check", "discoverability", "lazy-executor",
    "ram-manager", "observability",
)
# Esempi curati frequenti: argv tipizzato, mai segreti/valori.
EXAMPLES: dict[str, dict[str, Any]] = {
    "capability-atlas": {"prompt": "elenca shadow e limiti Serena",
        "argv": ["scripts/fang-capability", "search", "serena shadow limiti"],
        "data_class": "internal", "scope": "task"},
    "metarouter-mcp": {"prompt": "usa meta-router per SymPy factor",
        "argv": ["fang_use", "sympy-local", "public", "task"],
        "data_class": "public", "scope": "task"},
    "gateway-patterns": {"prompt": "verifica rug-pull definizioni MCP",
        "argv": ["scripts/fang-gateway-patterns", "verify"],
        "data_class": "internal", "scope": "task"},
    "wolfram-public": {"prompt": "integrale pubblico Wolfram",
        "argv": ["scripts/fang-math", "wolfram", "alpha", "<query-public>"],
        "data_class": "public", "scope": "task"},
    "sympy-local": {"prompt": "fattorizza x**2-1 locale",
        "argv": ["scripts/fang-math", "sympy", "factor", "x**2-1"],
        "data_class": "internal", "scope": "task"},
    "axle-lean": {"prompt": "verifica proof Lean pubblica",
        "argv": ["scripts/fang-math", "axle", "check", "<lean-public>"],
        "data_class": "public", "scope": "task"},
    "skill-registry": {"prompt": "trova skill testing max3",
        "argv": ["scripts/fang-skill-registry", "search", "python testing"],
        "data_class": "internal", "scope": "task"},
    "cohesion-check": {"prompt": "drift catalogo docs componenti",
        "argv": ["scripts/fang-cohesion-check"],
        "data_class": "internal", "scope": "task"},
    "discoverability": {"prompt": "route tool per ricerca pubblica",
        "argv": ["scripts/fang-discover", "route", "<query>"],
        "data_class": "public", "scope": "task"},
    "lazy-executor": {"prompt": "stato executor RAM admission",
        "argv": ["scripts/fang-lazy-executor", "status"],
        "data_class": "internal", "scope": "task"},
    "ram-manager": {"prompt": "budget RAM heavy one-shot",
        "argv": ["scripts/fang-ram-manager", "status"],
        "data_class": "internal", "scope": "task"},
    "observability": {"prompt": "alert quota outcome 14 giorni",
        "argv": ["scripts/fang-observability", "--days", "14"],
        "data_class": "internal", "scope": "task"},
}
ANTI_USE: dict[str, str] = {
    "wolfram-public": "mai INTERNAL/SECRET; locale SymPy preferita",
    "axle-lean": "mai codice privato; chiave operator assente=blocked",
    "metarouter-mcp": "task semplice: CLI canonica/originale, niente discovery",
    "gateway-patterns": "mai gateway residente/bulk install registry",
    "skill-registry": "mai caricare piu skill o skill remota auto-trust",
    "capability-atlas": "mai elenco completo residente; card max3",
}


def _p95(values: list[float]) -> float | None:
    if len(values) < 10:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1,
                              math.ceil(0.95 * len(ordered)) - 1)], 1)


_STATS_CACHE: dict[str, Any] = {}


def outcome_stats(db_path: Path | str | None = None) -> dict[str, Any]:
    """p95/decay da ledger reale read-only; UNKNOWN se n<10 o assente."""
    path = Path(db_path).expanduser() if db_path else OUTCOME_DB
    cache_key = f"{path}:{path.stat().st_mtime_ns if path.is_file() else 0}"
    if cache_key in _STATS_CACHE:
        return dict(_STATS_CACHE[cache_key])
    if not path.is_file():
        return {"n": 0, "p95_latency_ms": "UNKNOWN",
                "p95_cache_miss": "UNKNOWN", "last_ts": None,
                "decay": "UNKNOWN_no_ledger", "source": "outcome-ab"}
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = db.execute(
            "SELECT ts,latency_ms,cache_miss,critical FROM outcomes").fetchall()
    except sqlite3.Error:
        return {"n": 0, "p95_latency_ms": "UNKNOWN",
                "p95_cache_miss": "UNKNOWN", "last_ts": None,
                "decay": "UNKNOWN_schema", "source": "outcome-ab"}
    finally:
        db.close()
    lat = [float(r[1]) for r in rows if r[1]]
    miss = [float(r[2]) for r in rows if r[2] is not None]
    last = max((float(r[0]) for r in rows if r[0]), default=None)
    age_days = round((time.time() - last) / 86400, 2) if last else None
    decay = ("fresh" if age_days is not None and age_days <= 7 else
             "stale_proposta_revisione" if age_days is not None
             else "UNKNOWN")
    result = {"n": len(rows), "latency_n": len(lat),
            "p95_latency_ms": _p95(lat) or "UNKNOWN",
            "p95_cache_miss": _p95(miss) or "UNKNOWN",
            "critical": sum(int(r[3] or 0) for r in rows),
            "last_ts": last, "age_days": age_days, "decay": decay,
            "source": "outcome-ab-ledger-readonly",
            "note": "p95 solo n>=10; decay propone, mai promuove/declassa"}
    _STATS_CACHE[cache_key] = dict(result)
    return result


def definition_hash(card: dict[str, Any]) -> str:
    payload = {k: card.get(k) for k in (
        "id", "kind", "state", "command", "gate", "data_classes",
        "schema_tokens", "doc")}
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def card_v2(card: dict[str, Any],
            stats: dict[str, Any] | None = None) -> dict[str, Any]:
    cid = str(card.get("id", ""))
    kind, state = str(card.get("kind", "")), str(card.get("state", ""))
    frequent = cid in FREQUENT
    example = EXAMPLES.get(cid) or {
        "prompt": str(card.get("when", ""))[:90],
        "argv": [str(card.get("command", ""))[:110]],
        "data_class": (card.get("data_classes") or ["internal"])[0],
        "scope": "task"}
    failures = ["timeout/outcome_unknown: nessun retry cieco"]
    if state in ("blocked", "excluded"):
        failures.append(f"gate {state}: spiega, mai dispatch")
    if card.get("restart_required"):
        failures.append("restart MCP assistito, attach non dimostrato")
    if kind == "mcp":
        failures.append("rug-pull: definition-hash cambia=blocked_rugpull")
    if card.get("free_remote") or card.get("web_egress"):
        failures.append("quota/429 UNKNOWN; solo PUBLIC")
    if kind == "skill":
        failures.append("risk/conflict: una skill, review/escalation")
    fallback = ("scripts/fang-capability search/show (CLI canonica)"
                if cid != "capability-atlas" else
                "core-lite + spiegazione gate")
    if cid == "wolfram-public":
        fallback = "sympy-local INTERNAL; mai free per SECRET"
    elif cid == "axle-lean":
        fallback = "blocked chiave operator; Lean locale solo gate RAM"
    elif cid == "metarouter-mcp":
        fallback = "Atlas CLI canonica fang-capability"
    protocol = ("mcp: legacy/stateless dichiarato da verificare; "
                "discover/cache/MRTR/Tasks/Skills solo se dimostrato; "
                "Apps UI TUI non promessa; OAuth plugin non assunto"
                if kind in ("mcp", "mcp-profile") else
                "cli/skill locale; Skills-over-MCP Beta non assunto"
                if kind == "skill" else "locale/provider dichiarato")
    profiles = card.get("profiles") or (
        [card.get("profile")] if card.get("profile") else [])
    v2 = {
        "schema": "fangbridge.card-v2/1", "frequent12": frequent,
        "examples": [example],
        "anti_use": ANTI_USE.get(cid,
            "non usare fuori data-class/gate; alternativa Atlas search"),
        "failure_modes": failures[:4], "fallback": fallback,
        "p95": stats or {"p95_latency_ms": "UNKNOWN",
                         "p95_cache_miss": "UNKNOWN", "n": 0},
        "decay": (stats or {}).get("decay", "UNKNOWN"),
        "definition_hash": definition_hash(card),
        "protocol": protocol, "profile_refs": profiles,
        "rollback": "card v1 flag/config; core-lite invariato",
    }
    v2["approx_tokens"] = (len(json.dumps(v2, ensure_ascii=False)) + 3) // 4
    return v2


def enrich_card_v2(card: dict[str, Any],
                   stats: dict[str, Any] | None = None) -> dict[str, Any]:
    card = dict(card)
    card["card_v2"] = card_v2(card, stats)
    return card


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9][a-z0-9_-]{1,}", text.lower()))


def rank_cards(cards: list[dict[str, Any]], query: str, *,
               version: str = "v2", limit: int = 3) -> list[str]:
    terms = _terms(query)
    scored: list[tuple[int, str]] = []
    for card in cards:
        if card.get("kind") in ("component", "skill", "provider",
                                "mcp", "mcp-profile"):
            continue
        hay = " ".join(str(card.get(k, "")) for k in
                       ("id", "name", "kind", "state", "when", "gate", "doc"))
        if version == "v2":
            hay += " " + json.dumps(card.get("card_v2", {}),
                                     ensure_ascii=False)
            hay += " " + " ".join(card.get("tags", []) or [])
        low = hay.lower()
        score = sum(3 if t in str(card.get("id", "")).lower() else 1
                    for t in terms if t in low)
        # Anti-uso penalizza match solo da negazioni v2.
        if version == "v2" and score:
            anti = str(card.get("card_v2", {}).get("anti_use", "")).lower()
            if terms and all(t in anti for t in terms if t in low):
                score -= 2
        if score > 0:
            scored.append((score, str(card["id"])))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [cid for _, cid in scored[:limit]]


def load_dataset(path: Path | str | None = None) -> list[dict[str, Any]]:
    data = json.loads(Path(path or DATASET).read_text(encoding="utf-8"))
    return list(data["cases"])


def evaluate_selection(cards: list[dict[str, Any]],
                       cases: list[dict[str, Any]] | None = None
                       ) -> dict[str, Any]:
    cases = cases if cases is not None else load_dataset()

    def metrics(version: str) -> dict[str, Any]:
        p1 = p3 = r3 = fp = 0.0
        rows = []
        for case in cases:
            got = rank_cards(cards, case["prompt"], version=version)
            expected = set(case["expected"])
            anti = set(case.get("anti", []))
            hit = len(expected & set(got))
            p1 += bool(got and got[0] in expected)
            p3 += hit / max(len(got), 1)
            r3 += hit / max(len(expected), 1)
            fp += bool(anti & set(got))
            rows.append({"id": case["id"], "got": got,
                         "expected": sorted(expected),
                         "origin": case.get("origin", "synthetic")})
        n = max(len(cases), 1)
        return {"precision_at_1": round(p1 / n, 4),
                "precision_at_3": round(p3 / n, 4),
                "recall_at_3": round(r3 / n, 4),
                "anti_false_positive_rate": round(fp / n, 4),
                "rows": rows}

    v1, v2 = metrics("v1"), metrics("v2")
    origins: dict[str, int] = {}
    for case in cases:
        origins[case.get("origin", "synthetic")] = \
            origins.get(case.get("origin", "synthetic"), 0) + 1
    gate = (v2["precision_at_3"] >= v1["precision_at_3"]
            and v2["recall_at_3"] >= v1["recall_at_3"])
    return {"schema": "fangbridge.p2-selection-ab/1", "cases": len(cases),
            "origins": origins, "v1": v1, "v2": v2,
            "gate_precision_recall_non_inferior": gate,
            "promotion": "none_shadow; >=25 reali/variante+gate operator",
            "note": "dataset dichiarato; sintetici non outcome reali"}


def skill_conflicts(manifests: list[Any]) -> dict[str, Any]:
    """Coppie trigger sovrapposti: escalation, mai doppia skill."""
    pairs = []
    items = sorted(manifests, key=lambda m: m.id)
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            overlap = set(a.tags) & set(b.tags)
            union = set(a.tags) | set(b.tags)
            jaccard = len(overlap) / len(union) if union else 0.0
            if jaccard >= 0.5 and len(overlap) >= 3:
                pairs.append({"a": a.id, "b": b.id,
                              "overlap": sorted(overlap),
                              "jaccard": round(jaccard, 3),
                              "decision": "escalate_operator_o_cli_canonica",
                              "load": "max1"})
    pairs.sort(key=lambda p: (-p["jaccard"], p["a"], p["b"]))
    return {"skills": len(items), "conflict_pairs": len(pairs),
            "top": pairs[:20], "rule": "una skill; conflitto=escalation"}


def rank_skills(manifests: list[Any], query: str, *,
                data_class: str = "internal", limit: int = 3) -> list[str]:
    """Rerank deterministico id/tag sopra FTS: metadata only, max3."""
    terms = _terms(query)
    allowed = {"public": {"public"},
               "internal": {"public", "internal"},
               "secret": set()}.get(data_class, {"public"})
    scored = []
    for m in manifests:
        if m.data_class not in allowed:
            continue
        if any(r.startswith("injection") for r in m.risk_flags):
            continue
        score = 0
        for t in terms:
            if t in m.id.lower():
                score += 5
            if t in m.name.lower():
                score += 4
            if t in m.tags:
                score += 3
            if t in m.description.lower():
                score += 1
        if score:
            scored.append((score, m.id))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [sid for _, sid in scored[:limit]]


def evaluate_skills(registry: Any, manifests: list[Any] | None = None,
                    cases: list[dict[str, Any]] | None = None
                    ) -> dict[str, Any]:
    cases = [c for c in (cases or load_dataset()) if c.get("skill_expected")]
    p1 = p3 = r3 = 0.0
    rows = []
    for case in cases:
        got = rank_skills(manifests, case["prompt"],
                          data_class=case.get("data_class", "internal")) \
            if manifests is not None else [r["id"] for r in registry.search(
            case["prompt"], data_class=case.get("data_class", "internal"))]
        expected = set(case["skill_expected"])
        hit = len(expected & set(got))
        p1 += bool(got and got[0] in expected)
        p3 += hit / max(len(got), 1)
        r3 += hit / max(len(expected), 1)
        rows.append({"id": case["id"], "got": got,
                     "expected": sorted(expected)})
    n = max(len(cases), 1)
    return {"cases": len(cases), "precision_at_1": round(p1 / n, 4),
            "precision_at_3": round(p3 / n, 4),
            "recall_at_3": round(r3 / n, 4), "rows": rows,
            "note": "skill_expected dichiarate; max3 metadata, carica max1"}
