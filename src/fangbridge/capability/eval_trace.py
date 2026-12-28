"""Eval-trace capability discovery (doc 86 §Eval e trace).

Query reali etichettate: derivate da trigger/docs/uso (fonte dichiarata nel
dataset, con limiti). Metriche: recall@10, hit rate, blocco policy corretto,
latenza per stadio su local-host, token schema p95, zero privilegiati auto.

Gate wiring (promozione): recall@10 >= 0.90, schema p95 <= 5k,
discovery < 200 ms, zero privilegiati auto, contratto MCP invariato.
Se il gate fallisce: NESSUN wiring runtime; si registra evidenza/scarti e ci si
ferma con correzioni proposte.
"""
from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fangbridge.capability.contract import CapabilityCard
from fangbridge.capability.discovery import CapabilityIndex
from fangbridge.capability.registry import CardRegistry

GATE = {
    "recall_at_10_min": 0.90,
    "schema_p95_max": 5000,
    "discovery_ms_max": 200.0,
    "zero_privileged_auto": True,
}


@dataclass(frozen=True, slots=True)
class QueryCase:
    query: str
    expected_ids: tuple[str, ...]
    source: str
    expect_blocked: tuple[str, ...] = ()   # id che devono essere bloccati


@dataclass(frozen=True, slots=True)
class EvalMetrics:
    recall_at_10: float
    hit_rate: float
    policy_block_correct: float
    schema_tokens_p95: float
    schema_tokens_max: int
    discovery_ms_p95: float
    discovery_ms_max: float
    zero_privileged_auto: bool
    n_queries: int
    per_query: tuple[dict[str, Any], ...] = field(default_factory=tuple)


def _load_cases(path: str | Path) -> list[QueryCase]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cases: list[QueryCase] = []
    for item in data["cases"]:
        cases.append(QueryCase(
            query=str(item["query"]),
            expected_ids=tuple(str(x) for x in item.get("expected_ids", [])),
            source=str(item.get("source", "")),
            expect_blocked=tuple(str(x) for x in item.get("expect_blocked", [])),
        ))
    return cases


def _ids(cards: tuple[CapabilityCard, ...]) -> set[str]:
    return {c.id for c in cards}


def run_eval(registry: CardRegistry, cases: list[QueryCase],
             budget_tokens: int = 5000) -> EvalMetrics:
    index = CapabilityIndex(registry)
    recalls: list[float] = []
    hits: list[bool] = []
    block_ok: list[bool] = []
    schema_tokens: list[int] = []
    total_ms: list[float] = []
    privileged_auto = 0
    per_query: list[dict[str, Any]] = []

    for case in cases:
        result = index.discover(case.query, budget_tokens=budget_tokens)
        total_ms.append(result.latency_ms["total_ms"])
        schema_tokens.append(result.schema_tokens)

        # recall@10 sullo stadio 1+2 (chosen+deferred, ma solo id non bloccati)
        retrieved = result.recall_set_ids
        expected = set(case.expected_ids)
        hit = len(expected & set(retrieved)) / len(expected) if expected else 1.0
        recall = len(expected & set(retrieved[:10])) / len(expected) if expected else 1.0
        recalls.append(recall)
        hits.append(hit > 0 or not expected)

        # blocco policy: gli expect_blocked non devono comparire in chosen
        chosen_ids = result.chosen_ids
        blocked_ok = all(b not in chosen_ids for b in case.expect_blocked)
        block_ok.append(blocked_ok)

        # zero privilegiati auto
        for c in result.chosen:
            if c.policy.privileged:
                privileged_auto += 1

        per_query.append({
            "query": case.query,
            "source": case.source,
            "chosen": list(result.chosen_ids),
            "recall_at_10": recall,
            "hit": bool(hits[-1]),
            "block_ok": blocked_ok,
            "schema_tokens": result.schema_tokens,
            "total_ms": result.latency_ms["total_ms"],
            "latency_ms": result.latency_ms,
        })

    def p95(xs: list[float]) -> float:
        if not xs:
            return 0.0
        return float(sorted(xs)[int(0.95 * (len(xs) - 1))])

    return EvalMetrics(
        recall_at_10=round(statistics.fmean(recalls), 4),
        hit_rate=round(sum(hits) / len(hits), 4),
        policy_block_correct=round(sum(block_ok) / len(block_ok), 4),
        schema_tokens_p95=round(p95([float(x) for x in schema_tokens]), 1),
        schema_tokens_max=int(max(schema_tokens) if schema_tokens else 0),
        discovery_ms_p95=round(p95(total_ms), 3),
        discovery_ms_max=round(max(total_ms) if total_ms else 0.0, 3),
        zero_privileged_auto=(privileged_auto == 0),
        n_queries=len(cases),
        per_query=tuple(per_query),
    )


@dataclass(frozen=True, slots=True)
class GateResult:
    passed: bool
    checks: dict[str, dict[str, Any]]
    corrections: tuple[str, ...]


def evaluate_gate(m: EvalMetrics, mcp_contract_unchanged: bool = True) -> GateResult:
    checks: dict[str, dict[str, Any]] = {
        "recall@10>=0.90": {
            "value": m.recall_at_10, "min": GATE["recall_at_10_min"],
            "ok": m.recall_at_10 >= GATE["recall_at_10_min"]},
        "schema_p95<=5k": {
            "value": m.schema_tokens_p95, "max": GATE["schema_p95_max"],
            "ok": m.schema_tokens_p95 <= GATE["schema_p95_max"]},
        "discovery<200ms": {
            "value_ms": m.discovery_ms_p95, "max_ms": GATE["discovery_ms_max"],
            "ok": m.discovery_ms_p95 < GATE["discovery_ms_max"]},
        "zero_privileged_auto": {
            "ok": m.zero_privileged_auto},
        "contratto_mcp_invariato": {
            "ok": mcp_contract_unchanged},
    }
    corrections: list[str] = []
    if not checks["recall@10>=0.90"]["ok"]:
        corrections.append(
            f"recall@10={m.recall_at_10} < 0.90: ampliare tag/trigger o "
            "confrontare retrieval FTS5 vs embedding in stadio 1 (Fase 53)")
    if not checks["schema_p95<=5k"]["ok"]:
        corrections.append(
            f"schema p95={m.schema_tokens_p95} > 5000: ridurre token schema o budget")
    if not checks["discovery<200ms"]["ok"]:
        corrections.append(
            f"discovery p95={m.discovery_ms_p95}ms >= 200ms: profilare stadio recall/rerank")
    if not checks["zero_privileged_auto"]["ok"]:
        corrections.append("privilegiati auto-ammessi: fix selezione/gate")
    if not checks["contratto_mcp_invariato"]["ok"]:
        corrections.append("contratto MCP modificato: ripristinare profili/mcp.json")
    passed = all(c["ok"] for c in checks.values())
    return GateResult(passed=passed, checks=checks, corrections=tuple(corrections))
