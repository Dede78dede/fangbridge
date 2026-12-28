"""Fase66+Fase75 — osservabilita locale FangBridge (stdlib, sola lettura).

Aggregates metadata-only ledgers (free-pool, embed shadow, proxy shadow)
into a report: outcomes, latency, errors, quota use vs config, alerts.
Never reads prompts, responses or secret values. Free providers cost 0;
paid cost is reported as unknown unless a ledger records it explicitly.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import tomllib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STATE = Path.home() / ".local/state/fangbridge"
DEFAULTS = {
    "free_pool": STATE / "free-pool-ledger.sqlite3",
    "embed_shadow": STATE / "embed-shadow.sqlite3",
    "proxy_shadow": STATE / "proxy-shadow-ledger.sqlite3",
}


def _pct(vals: list[float], p: float) -> float | None:
    if not vals:
        return None
    vals = sorted(vals)
    return round(vals[min(len(vals) - 1, int(round(p * (len(vals) - 1))))], 1)


MAX_ROWS = 50_000


def _safe_int(value: Any) -> int:
    try:
        return int(float(value)) if isinstance(value, str) else int(value or 0)
    except (TypeError, ValueError):
        return 0


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _rows(path: Path, query: str, args: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    from urllib.parse import quote
    db = sqlite3.connect(f"file:{quote(str(path))}?mode=ro", uri=True, timeout=2)
    if " limit " not in query.lower():
        query = query.rstrip().rstrip(";") + f" LIMIT {MAX_ROWS}"
    db.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in db.execute(query, args)]
    except sqlite3.Error:
        return []
    finally:
        db.close()


def _parse_ts(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    return None


def _summarise(rows: list[dict[str, Any]], *, status_ok: Any = 200) -> dict[str, Any]:
    outcomes = Counter(str(r.get("outcome") or "unknown") for r in rows)
    errors = Counter(str(r.get("error_kind")) for r in rows if r.get("error_kind"))
    lat = [v for r in rows
           if (v := _safe_float(r.get("latency_ms"))) is not None]
    known = sum(n for k, n in outcomes.items() if k not in ("unknown", ""))
    stamps = [ts for ts in (_parse_ts(r.get("ts")) for r in rows)
              if ts is not None]
    return {
        "calls": len(rows),
        "success": sum(1 for r in rows if r.get("status") == status_ok),
        "tokens_in": sum(_safe_int(r.get("tokens_in")) for r in rows),
        "tokens_out": sum(_safe_int(r.get("tokens_out")) for r in rows),
        "latency_p50_ms": _pct(lat, 0.50),
        "latency_p95_ms": _pct(lat, 0.95),
        "outcomes": dict(sorted(outcomes.items())),
        "outcome_coverage": round(known / len(rows), 3) if rows else None,
        "outcome_unknown_ratio": round(
            outcomes.get("unknown", 0) / len(rows), 3) if rows else None,
        "last_ts": max(stamps) if stamps else None,
        "auth_errors": sum(1 for r in rows if r.get("status") in (401, 403)),
        "rate_limited": sum(1 for r in rows if r.get("status") == 429),
        "errors": dict(sorted(errors.items())),
        "cost_eur": None,
        "cost_note": "unknown: free/trial ledgers record no paid cost; 0 would be false precision",
    }


def build_report(config_path: Path, *, days: int = 14,
                 paths: dict[str, Path] | None = None,
                 now: float | None = None) -> dict[str, Any]:
    now = time.time() if now is None else now
    days = max(1, min(int(days), 90))
    cutoff = now - days * 86400
    paths = {**DEFAULTS, **(paths or {})}
    config = tomllib.loads(config_path.read_text(encoding="utf-8")) \
        if config_path.exists() else {}
    providers_cfg = config.get("providers", {})

    free_rows = [r for r in _rows(paths["free_pool"], "SELECT * FROM calls")
                  if (_parse_ts(r.get("ts")) or 0) >= cutoff]
    embed_rows = [r for r in _rows(paths["embed_shadow"], "SELECT * FROM embed_ledger")
                  if (_parse_ts(r.get("ts")) or 0) >= cutoff]
    proxy_rows = [r for r in _rows(paths["proxy_shadow"], "SELECT * FROM calls")
                  if (_parse_ts(r.get("ts")) or 0) >= cutoff]
    breakers = _rows(paths["free_pool"], "SELECT * FROM breakers")

    by_provider: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in free_rows:
        by_provider[str(row.get("provider"))].append(row)
    providers: dict[str, Any] = {}
    alerts: list[dict[str, str]] = []
    day_cutoff = now - 86400
    for name, rows in sorted(by_provider.items()):
        summary = _summarise(rows)
        quota = providers_cfg.get(name, {}).get("quota", {})
        today = [r for r in rows if (_parse_ts(r.get("ts")) or 0) >= day_cutoff]
        rpd = quota.get("rpd")
        summary["calls_24h"] = len(today)
        summary["quota_rpd"] = rpd
        summary["quota_rpd_used_ratio"] = round(len(today) / rpd, 3) if rpd else None
        providers[name] = summary
        if rpd and len(today) / rpd >= 0.8:
            alerts.append({"level": "warning", "kind": "quota_rpd",
                           "provider": name,
                           "message": f"{len(today)}/{rpd} calls in 24h"})
        if rows and summary["success"] / len(rows) < 0.5:
            alerts.append({"level": "warning", "kind": "success_rate",
                           "provider": name,
                           "message": f"success {summary['success']}/{len(rows)}"})
        if summary["outcome_coverage"] is not None and summary["outcome_coverage"] < 0.5:
            alerts.append({"level": "info", "kind": "outcome_coverage",
                           "provider": name,
                           "message": f"coverage {summary['outcome_coverage']}"})
        if summary["auth_errors"] >= 3:
            alerts.append({"level": "warning", "kind": "auth_errors",
                           "provider": name,
                           "message": f"{summary['auth_errors']} auth errors "
                                      "(401/403): chiave scaduta?"})
        if summary["rate_limited"] >= 5:
            alerts.append({"level": "warning", "kind": "rate_limited",
                           "provider": name,
                           "message": f"{summary['rate_limited']} risposte 429"})
        if (summary["calls"] >= 10
                and (summary["outcome_unknown_ratio"] or 0) > 0.2):
            alerts.append({"level": "warning", "kind": "outcome_unknown",
                           "provider": name,
                           "message": "unknown ratio "
                                      f"{summary['outcome_unknown_ratio']}"})
    free_summary = _summarise(free_rows)
    if free_summary["last_ts"] is not None and \
            free_summary["last_ts"] < now - 48 * 3600:
        alerts.append({"level": "info", "kind": "ledger_stale",
                       "provider": "free_pool",
                       "message": "ultimo record free-pool oltre 48h fa"})
    for breaker in breakers:
        until = _parse_ts(breaker.get("open_until")) or 0
        if until > now:
            alerts.append({"level": "warning", "kind": "breaker_open",
                           "provider": str(breaker.get("provider")),
                           "message": f"open until {breaker.get('open_until')}"})

    embed = _summarise(
        [{**r, "status": 200 if r.get("status") == "ok" else r.get("status"),
          "outcome": "success" if r.get("status") == "ok" else "error"}
         for r in embed_rows])
    embed.update({
        "texts": sum(_safe_int(r.get("texts")) for r in embed_rows),
        "cache_hits": sum(_safe_int(r.get("cache_hits")) for r in embed_rows),
    })
    proxy = _summarise(proxy_rows)
    for section, summary in (("embed_shadow", embed),
                             ("proxy_shadow", proxy)):
        if summary["calls"] >= 5 and \
                summary["success"] / summary["calls"] < 0.5:
            alerts.append({"level": "warning", "kind": "success_rate",
                           "provider": section,
                           "message": f"success {summary['success']}/"
                                      f"{summary['calls']}"})
    return {
        "generated_at": datetime.fromtimestamp(now, tz=timezone.utc).isoformat(),
        "window_days": days,
        "free_pool": {"summary": free_summary, "providers": providers},
        "embed_shadow": embed,
        "proxy_shadow": proxy,
        "alerts": alerts,
        "privacy": "metadata only; no prompts, responses or secret values read",
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [f"# Osservabilita FangBridge ({report['window_days']} giorni)",
             "", f"Generato: {report['generated_at']}", ""]
    for section in ("free_pool", "embed_shadow", "proxy_shadow"):
        data = report[section]
        summary = data.get("summary", data)
        lines += [f"## {section}", "",
                  f"- Chiamate: {summary['calls']}, successi: {summary['success']}",
                  f"- Token in/out: {summary['tokens_in']}/{summary['tokens_out']}",
                  f"- Latenza p50/p95 ms: {summary['latency_p50_ms']}/"
                  f"{summary['latency_p95_ms']}",
                  f"- Outcome: {json.dumps(summary['outcomes'], sort_keys=True)}",
                  f"- Copertura outcome: {summary['outcome_coverage']}",
                  f"- Errori: {json.dumps(summary['errors'], sort_keys=True)}", ""]
    lines += ["## Alert", ""]
    lines += [f"- [{a['level']}] {a['kind']} {a['provider']}: {a['message']}"
              for a in report["alerts"]] or ["- Nessuno"]
    lines += ["", report["privacy"], ""]
    return "\n".join(lines)


# --- Fase75: schema outcome allowlist + dedup/cooldown alert ---

OUTCOMES = ("ok", "error", "timeout", "denied", "unknown", "success",
            "quality", "transport", "outcome_unknown", "used")
UNKNOWN_REASONS = ("timeout_no_confirm", "process_dead", "not_recorded",
                   "provider_no_response")
_OUTCOME_FIELDS = ("decision_id", "ts", "component", "provider", "model",
                   "data_class", "outcome", "error_type", "latency_ms",
                   "tokens_in", "tokens_out", "cache_hit", "breaker_state",
                   "unknown_reason")


def normalize_outcome_record(record: dict[str, Any]) -> dict[str, Any]:
    """Record outcome allowlist-only: prompt/segreti/testo libero scartati.

    ``unknown`` resta esplicito con motivo enumerato, mai default
    silenzioso; session id solo come hash troncato. Mai retry su unknown:
    e' un esito terminale da registrare, non da riprovare in loop.
    """
    out: dict[str, Any] = {}
    for field in _OUTCOME_FIELDS:
        if field in record and isinstance(
                record[field], (str, int, float, bool)):
            out[field] = record[field]
    outcome = str(out.get("outcome") or "unknown")
    if outcome not in OUTCOMES:
        outcome = "unknown"
        out["unknown_reason"] = "not_recorded"
    out["outcome"] = outcome
    if outcome in ("unknown", "outcome_unknown"):
        if out.get("unknown_reason") not in UNKNOWN_REASONS:
            out["unknown_reason"] = "not_recorded"
    else:
        out.pop("unknown_reason", None)
    if record.get("session_id"):
        out["session_hash"] = hashlib.sha256(
            str(record["session_id"]).encode()).hexdigest()[:12]
    return out


def dedupe_alerts(alerts: list[dict[str, str]],
                  previous: dict[str, float] | None = None,
                  *, now: float,
                  cooldown_seconds: float = 86400) -> tuple[
                      list[dict[str, str]], dict[str, float]]:
    """Dedup per (kind, provider) con cooldown; stato puro, nessun I/O.

    Pensato per il digest daily esistente: nessun monitor frequente,
    nessun invio esterno. Ritorna (alert da mostrare, nuovo stato).
    """
    state = dict(previous or {})
    kept: list[dict[str, str]] = []
    for alert in alerts:
        key = f"{alert.get('kind', '?')}:{alert.get('provider', '?')}"
        last = state.get(key)
        if last is None or now - last >= cooldown_seconds:
            kept.append(alert)
            state[key] = now
    return kept, state
