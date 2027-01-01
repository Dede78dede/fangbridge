"""Test del ranking retrieval Fase53 con fixture sintetico unit-only.

Il benchmark storico resta un test separato e viene saltato con motivazione
quando il catalogo root e la classifica CSV approvata non sono versionati.
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
FIXTURE_DIR = REPO / "tests" / "fixtures" / "capability-unit-only"
HISTORICAL_CATALOG = REPO / "mcp-catalog.json"
HISTORICAL_CLASSIFICA = REPO / "docs" / "classifica-99-server.csv"
HISTORICAL_DATA_SKIP_REASON = (
    "benchmark storico richiede catalogo root e CSV classifica non versionati nel clean checkout; "
    "owner: Andrea; rimedio: pubblicare le fonti pubbliche approvate o mantenere il test sintetico separato"
)
sys.path.insert(0, str(REPO / "src"))

from fangbridge.capability import benchmark as benchmark_module  # noqa: E402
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
    catalog = json.loads(
        (FIXTURE_DIR / "catalog.synthetic-test-only.json").read_text(encoding="utf-8")
    )
    classifica = load_classifica_csv(
        (FIXTURE_DIR / "classifica.synthetic-test-only.csv").read_text(encoding="utf-8")
    )
    provider = json.loads(
        (FIXTURE_DIR / "provider.synthetic-test-only.json").read_text(encoding="utf-8")
    )
    return build_registry(catalog, classifica, provider)


def _historical_sources_present() -> bool:
    return HISTORICAL_CATALOG.is_file() and HISTORICAL_CLASSIFICA.is_file()


def test_keyword_overlap_deterministic_on_synthetic_fixture() -> None:
    cards = sorted(_registry().cards.values(), key=lambda c: c.id)
    query = "synthetic academic paper research search"
    first = keyword_overlap_rank(cards, query, k=10)
    second = keyword_overlap_rank(cards, query, k=10)
    assert first == second
    assert first[0] == "web.fixture-paper-search"


def test_recall_at_k() -> None:
    assert recall_at_k(["a", "b", "c"], {"c"}, 3) == 1.0
    assert recall_at_k(["a", "b", "c"], {"z"}, 3) == 0.0
    assert recall_at_k([], set(), 5) == 1.0


def test_p95() -> None:
    # p95 = xs[int(0.95 * (len(xs) - 1))]; per 1..100: xs[94] = 95
    assert p95(list(range(1, 101))) == 95.0


def test_fts5_tag_rank_hits_synthetic_fixture() -> None:
    index = CapabilityIndex(_registry())
    got = fts5_tag_rank(index, "synthetic academic paper research search", k=10)
    assert got[0] == "web.fixture-paper-search"


def test_run_benchmark_synthetic_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise report/metric wiring; these examples are not historical evidence."""
    monkeypatch.setattr(benchmark_module, "_load_registry", lambda root: _registry())
    report = run_benchmark(
        root=REPO,
        cases_path=FIXTURE_DIR / "cases.synthetic-test-only.json",
        repeats=3,
    )
    assert report["offline"] is True
    assert report["dataset"]["path"] == (
        "tests/fixtures/capability-unit-only/cases.synthetic-test-only.json"
    )
    assert report["dataset"]["n_total_cases"] == 3
    assert report["dataset"]["n_retrieval_cases"] == 2
    fts = report["methods"]["fts5_tag"]
    kw = report["methods"]["keyword_overlap"]
    assert fts["recall_at_10"] == 1.0
    assert fts["recall_at_5"] >= kw["recall_at_5"]
    assert fts["recall_at_10"] >= kw["recall_at_10"]
    assert report["verdict"]["gate_recall_at_10_passed"] is True


@pytest.mark.skipif(not _historical_sources_present(), reason=HISTORICAL_DATA_SKIP_REASON)
def test_run_benchmark_historical_gate() -> None:
    report = run_benchmark(root=REPO, repeats=3)
    assert report["offline"] is True
    assert report["dataset"]["n_total_cases"] == 22
    assert report["dataset"]["n_retrieval_cases"] == 20
    # Il riferimento Kaprekar appartiene a un dataset differente e non comparabile.
    assert report["reference_known_fts5"]["same_dataset_as_bench"] is False
    fts = report["methods"]["fts5_tag"]
    kw = report["methods"]["keyword_overlap"]
    for k in ("recall_at_5", "recall_at_10"):
        assert fts[k] >= kw[k], (k, fts[k], kw[k])
    assert report["verdict"]["gate_recall_at_10_passed"] is True
