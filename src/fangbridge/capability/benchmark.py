"""Benchmark retrieval stadio 1 capability discovery (Fase 53, offline).

Confronto riproducibile tra due metodi di ranking sullo stesso dataset:

- ``fts5_tag`` (attuale): FTS5 su (id, alias, description, tags) + rerank
  strutturale con overlap di tag (``CapabilityIndex`` stadio 1+2, ``rank``);
- ``keyword_overlap`` (baseline): overlap semplice di termini su
  (id + alias + description + tag), nessun FTS5, nessun BM25, nessun peso.

Metriche: recall@5, recall@10, latenza p95 per query, RAM (VmRSS delta per
costruire l'indice + peak RSS di processo). Tutto offline, nessuna rete,
nessuna chiave, nessuna installazione.

Dataset: ``config/capability-eval-cases.json`` (22 query etichettate, fonte
dichiarata per caso). I 2 casi "gate L1" con ``expected_ids`` vuoto testano il
blocco policy, non il retrieval: esclusi dalle metriche recall (20 casi di
retrieval). Riferimento noto FTS5 recall@5 0.9667 = RAG Kaprekar
(``evals/kaprekar_rag_queries.json``, 30 query authored) → dataset DIVERSO,
non confrontabile direttamente (dichiarato nell'output).
"""
from __future__ import annotations

import json
import re
import resource
import statistics
import sys
import time
from pathlib import Path
from typing import Any

from fangbridge.capability.contract import CapabilityCard
from fangbridge.capability.discovery import CapabilityIndex
from fangbridge.capability.registry import (  # noqa: E402
    CardRegistry,
    build_registry,
    load_classifica_csv,
)

SCHEMA = "fangbridge.capability-retrieval-bench/1"
_DEFAULT_CASES = Path("config/capability-eval-cases.json")
# Riferimento noto da un dataset diverso (RAG Kaprekar, Fase 45/ADR 0014).
_REF_KNOWN = {
    "recall_at_5": 0.9667,
    "dataset": "evals/kaprekar_rag_queries.json",
    "n_cases": 30,
    "provenance": "query authored-by-agent (bias dichiarato), corpus ~/kaprekar1",
    "same_dataset_as_bench": False,
}
_GATE_RECALL_AT_10 = 0.90

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _terms(text: str) -> list[str]:
    """Tokenizza: minuscolo, alfanumerico/underscore, lunghezza > 2, ordinati."""
    seen: set[str] = set()
    out: list[str] = []
    for tok in _TOKEN_RE.findall(text.lower()):
        if len(tok) > 2 and tok not in seen:
            seen.add(tok)
            out.append(tok)
    return sorted(out)


def _searchable_text(card: CapabilityCard) -> str:
    """Stessa superficie dell'indice FTS5 (id + alias + description + tag)."""
    return " ".join(
        [card.id, " ".join(card.aliases), card.description,
         " ".join(card.trigger.keywords)]
    )


def keyword_overlap_rank(
    cards: list[CapabilityCard], query: str, k: int = 10
) -> list[str]:
    """Baseline: rank per numero di termini query presenti nel testo card."""
    qterms = set(_terms(query))
    scored: list[tuple[int, str]] = []
    for card in cards:
        cterms = set(_terms(_searchable_text(card)))
        overlap = len(qterms & cterms)
        if overlap > 0:
            scored.append((overlap, card.id))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [cid for _, cid in scored[:k]]


def fts5_tag_rank(index: CapabilityIndex, query: str, k: int = 10) -> list[str]:
    """Attuale: FTS5 + rerank strutturale/tag (stadio 1+2), senza assembly."""
    return [c.id for c in index.rank(query, k=k)]


def recall_at_k(got: list[str], expected: set[str], k: int) -> float:
    """Frazione di id attesi presenti nei primi k restituiti."""
    if not expected:
        return 1.0
    return len(expected & set(got[:k])) / len(expected)


def p95(values: list[float]) -> float:
    if not values:
        return 0.0
    xs = sorted(values)
    return float(xs[int(0.95 * (len(xs) - 1))])


def _vmrss_kb() -> int:
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    except OSError:
        return 0
    return 0


def _load_registry(root: Path) -> CardRegistry:
    catalog = json.loads((root / "mcp-catalog.json").read_text(encoding="utf-8"))
    classifica = load_classifica_csv(
        (root / "docs" / "classifica-99-server.csv").read_text(encoding="utf-8")
    )
    provider = json.loads(
        (root / "config" / "free-pool.capabilities.json").read_text(encoding="utf-8")
    )
    return build_registry(catalog, classifica, provider)


def _time_rank(
    fn: Any, query: str, k: int, repeats: int
) -> tuple[list[str], float]:
    """Mediana del tempo di ranking su ``repeats`` esecuzioni (ms)."""
    got: list[str] = []
    samples: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        got = fn(query, k)
        samples.append((time.perf_counter() - t0) * 1000.0)
    return got, statistics.median(samples)


def run_benchmark(
    root: Path | None = None,
    cases_path: str | Path | None = None,
    repeats: int = 5,
) -> dict[str, Any]:
    """Esegue il benchmark e restituisce il report JSON-ready."""
    root = root or Path(__file__).resolve().parents[3]
    cases_path = Path(cases_path or (root / _DEFAULT_CASES))
    raw = json.loads(cases_path.read_text(encoding="utf-8"))
    all_cases: list[dict[str, Any]] = list(raw["cases"])
    registry = _load_registry(root)
    cards = sorted(registry.cards.values(), key=lambda c: c.id)

    # Casi di retrieval: expected_ids non vuoto (i 2 "gate L1" testano il blocco).
    retrieval_cases = [c for c in all_cases if c.get("expected_ids")]

    # RAM: indice FTS5 vs struttura keyword-overlap (VmRSS delta dalla base).
    base_rss = _vmrss_kb()
    kw_rss = _vmrss_kb()
    index = CapabilityIndex(registry)
    fts5_rss = _vmrss_kb()

    methods: dict[str, Any] = {
        "fts5_tag": {
            "label": "attuale (FTS5 + rerank strutturale/tag)",
            "fn": lambda q, k: fts5_tag_rank(index, q, k),
            "index_ram_kb": max(0, fts5_rss - base_rss),
        },
        "keyword_overlap": {
            "label": "baseline (keyword overlap semplice)",
            "fn": lambda q, k: keyword_overlap_rank(cards, q, k),
            "index_ram_kb": max(0, kw_rss - base_rss),
        },
    }

    k_values = (5, 10)
    results: dict[str, Any] = {}
    for name, spec in methods.items():
        per_query: list[dict[str, Any]] = []
        recalls: dict[int, list[float]] = {k: [] for k in k_values}
        latencies: list[float] = []
        for case in retrieval_cases:
            query = str(case["query"])
            expected = {str(x) for x in case["expected_ids"]}
            got, lat_ms = _time_rank(spec["fn"], query, 10, repeats)
            latencies.append(lat_ms)
            row: dict[str, Any] = {"query": query, "expected": sorted(expected)}
            for k in k_values:
                rec = recall_at_k(got, expected, k)
                recalls[k].append(rec)
                row[f"recall_at_{k}"] = round(rec, 4)
            row["top_10"] = got[:10]
            per_query.append(row)
        entry: dict[str, Any] = {
            "label": spec["label"],
            "index_ram_kb": spec["index_ram_kb"],
            "latency_ms_p95": round(p95(latencies), 3),
            "latency_ms_median": round(statistics.median(latencies), 3)
            if latencies
            else 0.0,
        }
        for k in k_values:
            entry[f"recall_at_{k}"] = round(statistics.fmean(recalls[k]), 4)
        entry["misses"] = [
            {"query": r["query"], "expected": r["expected"], "got": r["top_10"]}
            for r in per_query
            if r["recall_at_10"] < 1.0
        ]
        results[name] = entry

    fts = results["fts5_tag"]
    kw = results["keyword_overlap"]
    verdict = {
        "fts5_tag_gte_baseline_at_5": fts["recall_at_5"] >= kw["recall_at_5"],
        "fts5_tag_gte_baseline_at_10": fts["recall_at_10"] >= kw["recall_at_10"],
        "gate_doc86_recall_at_10": _GATE_RECALL_AT_10,
        "gate_recall_at_10_passed": fts["recall_at_10"] >= _GATE_RECALL_AT_10,
    }
    return {
        "schema": SCHEMA,
        "dataset": {
            "path": str(cases_path.relative_to(root)),
            "n_total_cases": len(all_cases),
            "n_retrieval_cases": len(retrieval_cases),
            "note": "casi gate L1 (expected_ids vuoto) esclusi dalle metriche recall",
        },
        "reference_known_fts5": _REF_KNOWN,
        "repeats": repeats,
        "methods": results,
        "verdict": verdict,
        "process_peak_rss_kb": int(
            getattr(resource.getrusage(resource.RUSAGE_SELF), "ru_maxrss", 0)
        ),
        "offline": True,
    }


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[3]
    repeats = 5
    if len(argv) > 1:
        try:
            repeats = max(1, int(argv[1]))
        except ValueError:
            print(f"uso: {Path(__file__).name} [repeats]", file=sys.stderr)
            return 2
    report = run_benchmark(root=root, repeats=repeats)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    v = report["verdict"]
    ok = v["fts5_tag_gte_baseline_at_10"] and v["gate_recall_at_10_passed"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
