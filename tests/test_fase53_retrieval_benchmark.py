"""Test benchmark retrieval stadio 1 (Fase 53) — offline, deterministico.

Copre: baseline keyword overlap determinista, ranking attuale FTS5+tag via
``CapabilityIndex.rank``, recall@k, report benchmark su dataset reale
(``config/capability-eval-cases.json``) con confronto vs riferimento noto e
gate doc86. Nessuna rete, nessuna chiave, nessuna installazione.
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from fangbridge.capability.benchmark import (  # noqa: E402
    fts5_tag_rank,
    keyword_overlap_rank,
    p95,
    recall_at_k,
    run_benchmark,
)
from fangbridge.capability.discovery import CapabilityIndex  # noqa: E402
from fangbridge.capability.registry import (  # noqa: E402
    CardRegistry,
    build_registry,
    load_classifica_csv,
)


@lru_cache(maxsize=1)
def _registry() -> CardRegistry:
    catalog = json.loads((REPO / "mcp-catalog.json").read_text(encoding="utf-8"))
    classifica = load_classifica_csv(
        (REPO / "docs" / "classifica-99-server.csv").read_text(encoding="utf-8")
    )
    provider = json.loads(
        (REPO / "config" / "free-pool.capabilities.json").read_text(encoding="utf-8")
    )
    return build_registry(catalog, classifica, provider)


def test_keyword_overlap_deterministic() -> None:
    r = _registry()
    cards = sorted(r.cards.values(), key=lambda c: c.id)
    q = "arxiv paper scientific search"
    a = keyword_overlap_rank(cards, q, k=10)
    b = keyword_overlap_rank(cards, q, k=10)
    assert a == b
    assert "web.fangbridge-arxiv" in a[:1]


def test_recall_at_k() -> None:
    assert recall_at_k(["a", "b", "c"], {"c"}, 3) == 1.0
    assert recall_at_k(["a", "b", "c"], {"z"}, 3) == 0.0
    assert recall_at_k([], set(), 5) == 1.0


def test_p95() -> None:
    # p95 = xs[int(0.95 * (len(xs) - 1))]; per 1..100: int(0.95 * 99) = 94 -> xs[94] = 95
    assert p95(list(range(1, 101))) == 95.0


def test_fts5_tag_rank_hits_arxiv() -> None:
    index = CapabilityIndex(_registry())
    got = fts5_tag_rank(index, "arxiv paper scientific search", k=10)
    assert got[0] == "web.fangbridge-arxiv"


def test_run_benchmark_offline_gate() -> None:
    report = run_benchmark(root=REPO, repeats=3)
    assert report["offline"] is True
    assert report["dataset"]["n_total_cases"] == 22
    assert report["dataset"]["n_retrieval_cases"] == 20
    # dataset diverso dal riferimento noto FTS5 0.9667 (RAG Kaprekar)
    assert report["reference_known_fts5"]["same_dataset_as_bench"] is False
    fts = report["methods"]["fts5_tag"]
    kw = report["methods"]["keyword_overlap"]
    for k in ("recall_at_5", "recall_at_10"):
        assert fts[k] >= kw[k], (k, fts[k], kw[k])
    assert report["verdict"]["gate_recall_at_10_passed"] is True
