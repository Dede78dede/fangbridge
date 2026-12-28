"""Fase206/211/219 allocatore: shadow globale, celle PUBLIC/INTERNAL promosse.

Deterministico, senza LLM aggiuntivo: classifica classe dati/intento e
propone la corsia piu economica verificabile. Non esegue provider, non
cambia default CodeWhale, non registra prompt: ledger solo hash/metadati.
Promozione per cella con beneficio appaiato >=10% e nessuna regressione
materiale (qualita, critici, latenza, turni), gate operator sempre.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import statistics
import time
import tomllib
from pathlib import Path
from typing import Any

LANES = {"bypass", "deterministic", "free_public", "local_internal",
         "pay_critical", "blocked_secret"}
SECRET_RE = re.compile(
    r"(api[_ -]?key|password|passwd|secret|token|private[_ -]?key|"
    r"\.env\b|secrets\.env|credenzial|chiave\s+(api|segreta))", re.I)
SIMPLE_RE = re.compile(
    r"^(ok|okay|ciao|grazie|fatto|continua|prosegui)\b", re.I)
GIT_RE = re.compile(r"\b(git|head|commit|dirty|branch|push|ci|repo|repository)\b", re.I)
MATH_RE = re.compile(r"\b(kaprekar|6174|fibonacci|phi|φ|prim[io]|equazion|calcol|dimostr|teorema|sympy|wolfram|axle|lean)\b", re.I)
TOOL_RE = re.compile(r"\b(mcp|tool|server|skill|atlas|meta-?router|executor|attiva|activate|capabilit)\b", re.I)
PUBLIC_RE = re.compile(r"\b(ricerca|research|confront|spiega|explain|pubblic|public|notizie|paper|arxiv|web|internet|secondo parere|bozza)\b", re.I)
INTERNAL_RE = re.compile(r"\b(fangbridge|codewhale|local-host|pc|progetto|repo|codice|refactor|debug|test|config|hook|engram|memoria)\b", re.I)
CRITICAL_RE = re.compile(r"\b(critic|critical|produzione|security|sicurezza|architettur|decisione strutturale|irreversibil|pubblica|deploy)\b", re.I)


def load_config(root: Path | str = ".") -> dict[str, Any]:
    path = Path(root) / "config/lane-allocator.toml"
    if not path.is_file():
        return {"enabled": True, "mode": "shadow", "zero_pay": True,
                "promotion_benefit_ratio": 0.10, "promotion_min_pairs": 10,
                "quality_tolerance": 0.05, "latency_regression_ratio": 0.10,
                "context_budget_tokens": 500, "evidence_budget_tokens": 300,
                "free_public": {"providers": ["inferway-free"]},
                "promotion_cells": {"public_evidence_skeleton": {
                    "enabled": True, "data_class": "public",
                    "metric": "total_tokens", "benefit_ratio": 0.10,
                    "min_pairs": 10, "quality_tolerance": 0.05,
                    "latency_regression_ratio": 0.10,
                    "eligible": True, "promoted": True,
                    "output_skeleton": ["Risposta", "Perche", "Caveat"],
                    "output_max_words": 180}}}
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4)


def classify(prompt: str, data_class: str | None = None,
             zero_pay: bool | None = None,
             config: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = config or load_config()
    text = " ".join(prompt.split())
    low = text.lower()
    zero = bool(cfg.get("zero_pay", True) if zero_pay is None else zero_pay)
    secret = bool(SECRET_RE.search(low))
    if secret:
        dc = "secret"
    elif data_class in {"public", "internal", "secret"}:
        dc = data_class
    elif INTERNAL_RE.search(low):
        dc = "internal"
    else:
        dc = "public"
    words = len(text.split())
    complexity = min(1.0, words / 120 + (0.25 if CRITICAL_RE.search(low) else 0)
                     + (0.15 if text.count("?") > 1 else 0))
    lane = "bypass"; reason = "task semplice: core-lite/diretto, niente Atlas"
    capability = None; provider = None; evidence = False
    meta_router = False; execution = "shadow_proposal"
    if dc == "secret":
        lane = "blocked_secret"; execution = "blocked_gate"
        reason = "SECRET: mai web/free/skill; gate operator e processo locale"
    elif SIMPLE_RE.search(low) and words <= 8:
        lane = "bypass"
    elif GIT_RE.search(low) and words <= 35 and not CRITICAL_RE.search(low):
        lane = "deterministic"; capability = "git-status"
        reason = "fatto Git locale calcolabile: zero token modello"
    elif MATH_RE.search(low) and dc == "public":
        lane = "free_public"; capability = "math-evidence"
        evidence = True
        reason = "matematica PUBLIC: evidenza deterministica minima + free"
    elif TOOL_RE.search(low) and words > 8:
        lane = "local_internal" if dc == "internal" else "free_public"
        capability = "atlas-max3"; meta_router = True
        reason = "tool occasionale/ignoto: Atlas max3, meta-router limitato"
    elif dc == "public" and (PUBLIC_RE.search(low) or complexity >= 0.25):
        lane = "free_public"; capability = "free-pool"
        reason = "esplorazione PUBLIC: free-pool quota-aware, zero pay"
    elif dc == "internal":
        lane = "local_internal"; capability = "engram-ft5-atlas-max3"
        reason = "INTERNAL: locale Engram/FTS5/Atlas max3, mai free/web"
    if CRITICAL_RE.search(low) and dc != "secret" and complexity >= 0.40:
        if zero:
            execution = "blocked_zero_pay_fallback_local_or_free"
            reason += "; critical ma zero-pay: nessun fallback pay silenzioso"
        else:
            lane = "pay_critical"; execution = "gate_operator"
            reason = "critical: modello forte solo con credito e gate operator"
    if lane == "free_public":
        providers = (cfg.get("free_public") or {}).get("providers") or []
        provider = providers[0] if providers else None
    cell_cfg = ((cfg.get("promotion_cells") or {})
                .get("public_evidence_skeleton") or {})
    promoted_cell = bool(
        lane == "free_public" and dc == "public"
        and capability in {"math-evidence", "free-pool"}
        and execution == "shadow_proposal"
        and not re.search(r"\b(critic|critical|produzione|security|sicurezza|"
                          r"architettur|decisione strutturale|irreversibil|deploy)\b", low)
        and cell_cfg.get("enabled") and cell_cfg.get("eligible")
        and cell_cfg.get("promoted")
        and cell_cfg.get("data_class") == "public")
    internal_cell_cfg = ((cfg.get("promotion_cells") or {})
                         .get("internal_complex_discovery") or {})
    # Fase219: eccezione operator latenza assoluta. eligible resta false
    # (relativa +32,9% FAIL); promozione solo se evidenza assoluta
    # registrata <= soglia eccezione e promoted_by operator.
    internal_exception = bool(
        internal_cell_cfg.get("promotion_exception") == "latency_absolute_ms"
        and float(internal_cell_cfg.get("evidence_latency_absolute_ms") or 999)
        <= float(internal_cell_cfg.get("latency_exception_max_ms") or 0)
        and internal_cell_cfg.get("promoted_by") == "operator")
    promoted_internal = bool(
        lane == "local_internal" and dc == "internal"
        and capability == "atlas-max3" and execution == "shadow_proposal"
        and internal_cell_cfg.get("enabled")
        and (internal_cell_cfg.get("eligible") or internal_exception)
        and internal_cell_cfg.get("promoted")
        and internal_cell_cfg.get("data_class") == "internal")
    if promoted_cell:
        evidence = True
        execution = "promoted_cell"
        reason += "; cella PUBLIC evidence+skeleton promossa da operator"
    elif promoted_internal:
        execution = "promoted_cell"
        reason += "; cella INTERNAL discovery complessa promossa da operator (eccezione latenza assoluta 1,4ms)"
    context = 0 if lane in {"bypass", "deterministic", "blocked_secret"} else min(
        int(cfg.get("context_budget_tokens", 500)), 180 + int(complexity * 320))
    passport = egress = None
    try:
        from fangbridge.capability_passport import egress_decision, summary
        passport = summary(provider or capability)
        if passport and passport.get("known"):
            dest = {"inferway-provider": "inferway-api",
                    "baseten-provider": "baseten-model-apis",
                    "malibu-provider": "malibu-api",
                    "manus-task-shadow": "manus-api"}.get(passport["id"], "local")
            egress = egress_decision(passport["id"], dc, dest,
                                     "explore" if dest != "local" else "status")
    except Exception:
        passport = {"known": False, "trusted_shadow": False,
                    "negative": ["passport_unavailable"]}
    return {
        "schema": "fangbridge.lane-plan/1", "mode": cfg.get("mode", "shadow"),
        "lane": lane, "data_class": dc, "reason": reason,
        "complexity": round(complexity, 3), "capability": capability,
        "provider": provider, "evidence_pack": evidence,
        "evidence_budget_tokens": int(cfg.get("evidence_budget_tokens", 300)) if evidence else 0,
        "meta_router": meta_router, "atlas_max_cards": 3 if meta_router else 0,
        "engram_max_fragments": 3 if lane == "local_internal" else 0,
        "context_budget_tokens": context, "zero_pay": zero,
        "execution": execution, "passport": passport, "egress": egress,
        "promotion_cell": ("public_evidence_skeleton" if promoted_cell else
                           "internal_complex_discovery" if promoted_internal
                           else None),
        "promoted": promoted_cell or promoted_internal,
        "output_skeleton": list(cell_cfg.get("output_skeleton") or []) if promoted_cell else [],
        "output_max_words": int(cell_cfg.get("output_max_words") or 180) if promoted_cell else None,
        "prompt_hash": hashlib.sha256(text.encode()).hexdigest(),
        "prompt_tokens_est": _tokens(text),
        "rollback": ("config promotion_cells.public_evidence_skeleton.promoted=false; "
                     "core-lite + CLI broker") if promoted_cell else
                    ("config promotion_cells.internal_complex_discovery.promoted=false; "
                     "core-lite + CLI broker") if promoted_internal else
                    "core-lite + CLI broker; allocatore shadow disattivabile",
    }


def evidence_pack(facts: list[Any], budget_tokens: int = 300) -> dict[str, Any]:
    """Evidence pack minimo: fatti JSON cappati, hash per exact handle."""
    raw = json.dumps(facts, ensure_ascii=False, sort_keys=True, default=str)
    cap_chars = max(80, budget_tokens * 4)
    truncated = len(raw) > cap_chars
    kept = raw[:cap_chars]
    return {"schema": "fangbridge.evidence-pack/1", "facts_json": kept,
            "tokens_est": _tokens(kept), "budget_tokens": budget_tokens,
            "truncated": truncated,
            "sha256": hashlib.sha256(raw.encode()).hexdigest(),
            "note": "dettaglio completo solo on-demand via exact handle locale"}


def record_plan(plan: dict[str, Any], config: dict[str, Any] | None = None) -> Path:
    cfg = config or load_config()
    path = Path(str(cfg.get("ledger_path",
                "~/.local/state/fangbridge/lane-allocator.jsonl"))).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    row = {"ts": time.time(), **{k: plan.get(k) for k in (
        "lane", "data_class", "complexity", "capability", "provider",
        "meta_router", "context_budget_tokens", "zero_pay", "execution",
        "promotion_cell", "promoted", "prompt_hash", "prompt_tokens_est")}}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def _total_tokens(arm: dict[str, Any]) -> float:
    """Token totali prompt+output da campi espliciti o componenti."""
    if arm.get("total_tokens") is not None:
        return float(arm["total_tokens"])
    prompt = arm.get("prompt_tokens", arm.get("cache_miss"))
    if prompt is not None or arm.get("output_tokens") is not None:
        return float(prompt or 0) + float(arm.get("output_tokens") or 0)
    return 0.0


def promotion_gate(pairs: list[dict[str, Any]],
                   config: dict[str, Any] | None = None,
                   cell: str | None = None) -> dict[str, Any]:
    """Gate operator 2026-12-28: beneficio >=10%, nessuna regressione.

    Default legacy: beneficio = riduzione mediana appaiata cache-miss
    (o turns se miss assenti). Fase210: cell=
    "public_evidence_skeleton" usa config promotion_cells e metrica
    total_tokens (prompt+output), solo coppie PUBLIC; e la metrica
    adottata per free-pool evidence+skeleton, dove evidence aumenta il
    prompt ma skeleton riduce output/troncamento. Qualita non inferiore
    oltre tolleranza, zero critici treatment, latenza mediana non
    peggiore oltre soglia, turni mediani non peggiori.
    Fase211/219: promoted=true se gate passa, o eccezione latenza assoluta
    operator registrata (eligible resta false); mode globale shadow resta.
    """
    cfg = config or load_config()
    cell_cfg: dict[str, Any] = {}
    if cell:
        cell_cfg = ((cfg.get("promotion_cells") or {}).get(cell) or {})
    benefit_req = float(cell_cfg.get(
        "benefit_ratio", cfg.get("promotion_benefit_ratio", 0.10)))
    min_pairs = int(cell_cfg.get(
        "min_pairs", cfg.get("promotion_min_pairs", 10)))
    q_tol = float(cell_cfg.get(
        "quality_tolerance", cfg.get("quality_tolerance", 0.05)))
    lat_req = float(cell_cfg.get(
        "latency_regression_ratio",
        cfg.get("latency_regression_ratio", 0.10)))
    metric = str(cell_cfg.get("metric") or "cache_miss")
    required_dc = cell_cfg.get("data_class")
    reductions, qdiffs, lat_ratios, lat_abs, turn_diffs = [], [], [], [], []
    critical = 0
    data_classes_ok = True
    for pair in pairs:
        c, t = pair.get("control") or {}, pair.get("treatment") or {}
        critical += int(bool(t.get("critical")))
        if required_dc:
            pair_dc = pair.get("data_class") or c.get("data_class") or t.get("data_class")
            data_classes_ok = data_classes_ok and pair_dc == required_dc
        if metric == "total_tokens":
            cm, tm = _total_tokens(c), _total_tokens(t)
        else:
            cm, tm = float(c.get("cache_miss") or 0), float(t.get("cache_miss") or 0)
        if cm > 0:
            reductions.append((cm - tm) / cm)
        elif metric != "total_tokens" and c.get("turns") and t.get("turns") is not None:
            reductions.append((float(c["turns"]) - float(t["turns"])) / float(c["turns"]))
        if c.get("quality") is not None and t.get("quality") is not None:
            qdiffs.append(float(t["quality"]) - float(c["quality"]))
        if c.get("latency_ms") and t.get("latency_ms") is not None:
            lat_ratios.append(float(t["latency_ms"]) / float(c["latency_ms"]) - 1)
            lat_abs.append(float(t["latency_ms"]) - float(c["latency_ms"]))
        if c.get("turns") is not None and t.get("turns") is not None:
            turn_diffs.append(float(t["turns"]) - float(c["turns"]))
    benefit = statistics.median(reductions) if reductions else None
    qdiff = statistics.median(qdiffs) if qdiffs else None
    lat = statistics.median(lat_ratios) if lat_ratios else None
    lat_abs_med = statistics.median(lat_abs) if lat_abs else None
    turns = statistics.median(turn_diffs) if turn_diffs else None
    checks = {
        "min_pairs": len(pairs) >= min_pairs,
        "benefit_ge_10pct": benefit is not None and benefit >= benefit_req,
        "quality_noninferior": qdiff is not None and qdiff >= -q_tol,
        "zero_critical": critical == 0,
        "latency_no_regression": lat is None or lat <= lat_req,
        "turns_no_regression": turns is None or turns <= 0,
    }
    if cell:
        checks["cell_configured_enabled"] = bool(cell_cfg.get("enabled"))
        checks["data_class_match"] = data_classes_ok
    eligible = all(checks.values())
    # Fase219 eccezione operator: eligible NON cambia (relativa FAIL resta);
    # eligible_with_exception richiede tutti gli altri check + latenza
    # assoluta mediana <= soglia config e promoted_by operator.
    exception_ok = bool(
        cell and not eligible
        and cell_cfg.get("promotion_exception") == "latency_absolute_ms"
        and cell_cfg.get("promoted_by") == "operator"
        and lat_abs_med is not None
        and lat_abs_med <= float(cell_cfg.get("latency_exception_max_ms") or 0)
        and all(v for k, v in checks.items()
                if k != "latency_no_regression"))
    return {"schema": "fangbridge.lane-promotion-gate/1", "pairs": len(pairs),
            "cell": cell, "metric": metric, "data_class": required_dc,
            "min_pairs": min_pairs, "benefit_median": benefit,
            "benefit_required": benefit_req, "quality_diff_median": qdiff,
            "latency_regression_median": lat,
            "latency_absolute_median_ms": lat_abs_med,
            "eligible_with_exception": eligible or exception_ok,
            "promotion_exception": cell_cfg.get("promotion_exception"),
            "turn_diff_median": turns,
            "critical_treatment": critical, "checks": checks,
            "eligible": eligible,
            "promoted": bool(cell and (eligible or exception_ok)
                             and cell_cfg.get("promoted")),
            "gate": "operator: cella promossa" if cell and cell_cfg.get("promoted")
                    else "operator esplicito sempre richiesto"}
