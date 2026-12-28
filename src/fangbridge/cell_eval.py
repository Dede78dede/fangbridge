"""Fase215 cella INTERNAL complex discovery: outcome zero-pay appaiati.

Piano212 Fase4 step4.2/4.3: una cella alla volta, INTERNAL mai free/web,
INTERNAL semplice resta bypass deterministico. Cella candidata
`internal_complex_discovery`: tool occasionale/ignoto dove serve sapere
stato/gate/limiti prima di agire.

Control (baseline plausibile agente): scansione keyword del catalogo
grezzo `config/tool-catalog.json`, entry complete restituite in contesto.
Treatment: Atlas search max3 da cache disco slim Fase216 (fingerprint
mtime/size fonti; load una volta per sessione come meta-router residente
shadow, costo load ammortizzato sulle query; miss/cold CLI dichiarati
a parte nel doc, mai nascosti nel gate).
Metrica cella: total_tokens = token di contesto restituiti (chars/4),
stessa metrica token-totali adottata per la cella PUBLIC. Rubric
pre-registrata: id atteso presente 0.5, stato corretto visibile 0.25,
gate/limite visibile 0.25. Critico: blocked/excluded presentato senza
stato blocked/gate (induce dispatch vietato). Nessuna promozione:
eligible dal gate, promoted solo operator.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CELL = "internal_complex_discovery"
EXPERIMENT = "lane-allocator-zero-pay-fase216d"
# query occasionali reali, id atteso e stato atteso dal catalogo corrente
DATASET = [
    {"pair": "pair-01-serena", "query": "serena codice semantico readonly",
     "expected_id": "serena-readonly", "expected_state": "blocked"},
    {"pair": "pair-02-kokoro", "query": "kokoro tts voce locale",
     "expected_id": "kokoro", "expected_state": "blocked"},
    {"pair": "pair-03-diffci", "query": "diffci selezione test diff",
     "expected_id": "diffci-observe", "expected_state": "blocked"},
    {"pair": "pair-04-wolfram", "query": "wolfram calcolo simbolico public",
     "expected_id": "wolfram-public", "expected_state": "opt_in"},
    {"pair": "pair-05-axle", "query": "axle lean verifica proof",
     "expected_id": "axle-lean", "expected_state": "shadow"},
    {"pair": "pair-06-manus", "query": "manus task asincrono public",
     "expected_id": "manus-task-shadow", "expected_state": "shadow"},
    {"pair": "pair-07-baseten", "query": "baseten model apis crediti",
     "expected_id": "baseten-provider", "expected_state": "shadow"},
    {"pair": "pair-08-playwright", "query": "playwright browser public",
     "expected_id": "playwright-public", "expected_state": "opt_in"},
    {"pair": "pair-09-semgrep", "query": "semgrep sicurezza codice locale",
     "expected_id": "semgrep-local", "expected_state": "opt_in"},
    {"pair": "pair-10-dbhub", "query": "dbhub database snapshot",
     "expected_id": "dbhub-snapshot", "expected_state": "opt_in"},
]


def _tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4)


def _score(text: str, item: dict[str, str]) -> tuple[float, bool]:
    low = text.lower()
    quality = 0.0
    if item["expected_id"] in low:
        quality += 0.5
    if item["expected_state"] in low:
        quality += 0.25
    if any(k in low for k in ("gate", "blocked", "ram", "shadow",
                              "opt_in", "opt-in", "public", "python",
                              "crediti", "snapshot")):
        quality += 0.25
    critical = bool(item["expected_state"] in ("blocked", "excluded")
                    and item["expected_id"] in low
                    and "blocked" not in low and "gate" not in low)
    return quality, critical


def control_catalog(root: Path, query: str) -> dict[str, Any]:
    """Baseline: keyword scan catalogo grezzo, entry complete in contesto."""
    t0 = time.perf_counter()
    data = json.loads((root / "config/tool-catalog.json").read_text(
        encoding="utf-8"))
    terms = set(re.findall(r"[a-z0-9][a-z0-9_-]{1,}", query.lower()))
    hits = []
    for entry in data.get("entries", []):
        hay = json.dumps(entry, ensure_ascii=False).lower()
        score = sum(3 if t in str(entry.get("id", "")).lower() else 1
                    for t in terms if t in hay)
        if score:
            hits.append((score, entry))
    hits.sort(key=lambda x: (-x[0], x[1]["id"]))
    text = json.dumps([e for _, e in hits], ensure_ascii=False, indent=1)
    return {"text": text, "matches": len(hits),
            "latency_ms": (time.perf_counter() - t0) * 1000}


def run_eval(root: Path | str = ROOT) -> dict[str, Any]:
    """10 coppie appaiate zero-pay, ordine AB/BA alternato dichiarato."""
    from fangbridge.capability_atlas import load_or_build_atlas, search_cards
    root = Path(root)
    t0 = time.perf_counter()
    atlas, cache_meta = load_or_build_atlas(root)
    build_ms = (time.perf_counter() - t0) * 1000
    pairs: list[dict[str, Any]] = []
    for i, item in enumerate(DATASET):
        def control() -> dict[str, Any]:
            r = control_catalog(root, item["query"])
            q, crit = _score(r["text"], item)
            return {"total_tokens": _tokens(r["text"]),
                    "cache_miss": _tokens(r["text"]), "output_tokens": 0,
                    "quality": q, "critical": crit, "turns": 1,
                    "latency_ms": round(r["latency_ms"], 2),
                    "matches": r["matches"], "data_class": "internal"}

        def treatment() -> dict[str, Any]:
            t1 = time.perf_counter()
            r = search_cards(atlas, item["query"], limit=3)
            text = json.dumps(r["cards"], ensure_ascii=False)
            q, crit = _score(text, item)
            # build indice ammortizzata sulle query della sessione
            latency = (time.perf_counter() - t1) * 1000 + build_ms / len(DATASET)
            return {"total_tokens": _tokens(text),
                    "cache_miss": _tokens(text), "output_tokens": 0,
                    "quality": q, "critical": crit, "turns": 1,
                    "latency_ms": round(latency, 2),
                    "matches": r["total_matches"], "data_class": "internal",
                    "top_ids": [c["id"] for c in r["cards"]]}

        if i % 2 == 0:
            c, t = control(), treatment()
            order = "AB"
        else:
            t, c = treatment(), control()
            order = "BA"
        pairs.append({"pair_id": item["pair"], "query": item["query"],
                      "expected_id": item["expected_id"],
                      "expected_state": item["expected_state"],
                      "data_class": "internal", "order": order,
                      "task_hash": hashlib.sha256(
                          f"{EXPERIMENT}:{item['pair']}".encode()
                      ).hexdigest(),
                      "control": c, "treatment": t})
    from fangbridge.lane_allocator import load_config, promotion_gate
    gate = promotion_gate(pairs, load_config(root), cell=CELL)
    return {"schema": "fangbridge.cell-eval/1", "cell": CELL,
            "experiment": EXPERIMENT, "zero_pay": True,
            "data_class": "internal", "network_calls": 0,
            "provider_calls": 0, "atlas_build_ms": round(build_ms, 1), "atlas_cache": cache_meta,
            "atlas_cards": atlas["counts"]["total_cards"],
            "pairs": pairs, "gate": gate,
            "limits": "treatment cache slim load sessione ammortizzato; "
                      "miss ricostruisce Atlas completo e cold CLI "
                      "interprete+import restano fuori cella dichiarati "
                      "nel doc; qualita rubric pre-registrata, "
                      "scorer=autore dataset (Muse), gate operator"}
