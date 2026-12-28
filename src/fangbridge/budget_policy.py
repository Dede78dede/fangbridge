"""Fase77 — budget CodeWhale automatico/dinamico (stdlib).

Enforcement reale:
- wrapper headless: scelta provider/modello/reasoning/turn/tool per-run,
  sessione fresca, ledger usage, stop processo a cap cache-miss di fase;
- config nativa: compaction/workshop/subagent piu' stretti (soft);
- hook interattivo: alert/checkpoint soft, nessun blocco TUI inventato.

Nessun prompt/segreto nel ledger/checkpoint: solo metadati e hash.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import tomllib
from dataclasses import asdict, dataclass
from datetime import datetime, time as dtime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY = ROOT / "config" / "budget-policy.toml"
DATA_CLASSES = ("public", "internal", "secret")
_SECRET_RE = re.compile(
    r"(?i)(api[_-]?key|token|secret|password|authorization)\s*[:=]\s*\S+")


@dataclass(frozen=True)
class Plan:
    phase: str
    task_class: str
    data_class: str
    provider: str
    model: str
    reasoning: str
    max_turns: int
    max_tool_calls: int
    tool_output_chars: int
    cap_cache_miss: int
    used_cache_miss: int
    remaining_cache_miss: int
    scale: float
    fresh_session: bool
    compress_prompt: bool
    allowed: bool
    reason: str
    compression_mode: str = "auto"
    compression_reason: str = "default"
    prompt_source: str = "inline"
    prompt_kind: str = "generic"
    required_sections: tuple[str, ...] = ()
    max_output_tokens: int | None = None
    target_output_tokens: int | None = None
    max_total_tool_calls: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)



def _parse_dt(value: str | datetime | None,
              tz_name: str = "Europe/Rome") -> datetime:
    tz = ZoneInfo(tz_name)
    if value is None:
        return datetime.now(tz)
    dt = value if isinstance(value, datetime) else datetime.fromisoformat(
        str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    return dt.astimezone(tz)


def _hhmm(value: str) -> dtime:
    h, m = str(value).split(":", 1)
    return dtime(int(h), int(m))


def peak_cost_status(policy: dict[str, Any], *, provider: str = "",
                     model: str = "",
                     now: str | datetime | None = None) -> dict[str, Any]:
    """Stato peak DeepSeek; finestre definite UTC, display locale."""
    cfg = policy.get("peak_pricing", {})
    tz_name = str(cfg.get("timezone", "Europe/Rome"))
    tz = ZoneInfo(tz_name)
    local = _parse_dt(now, tz_name)
    utc = local.astimezone(timezone.utc)
    holidays = {str(x) for x in cfg.get("chinese_public_holidays", [])}
    windows = cfg.get("utc_windows", [["01:00", "04:00"],
                                      ["06:00", "10:00"]])
    weekdays = {int(x) for x in cfg.get("utc_weekdays", [0, 1, 2, 3, 4])}
    is_peak, window_end = False, None
    if cfg.get("enabled", True) and utc.weekday() in weekdays \
            and utc.date().isoformat() not in holidays:
        for start_s, end_s in windows:
            start = datetime.combine(utc.date(), _hhmm(start_s),
                                     tzinfo=timezone.utc)
            end = datetime.combine(utc.date(), _hhmm(end_s),
                                   tzinfo=timezone.utc)
            if start <= utc < end:
                is_peak, window_end = True, end
                break
    next_peak = None
    for offset in range(10):
        day = utc.date() + timedelta(days=offset)
        if day.weekday() not in weekdays or day.isoformat() in holidays:
            continue
        for start_s, _ in windows:
            cand = datetime.combine(day, _hhmm(start_s),
                                    tzinfo=timezone.utc)
            if cand > utc:
                next_peak = cand
                break
        if next_peak:
            break
    provider_l, model_l = provider.lower(), model.lower()
    applies = provider_l in {str(x).lower()
                             for x in cfg.get("providers", ["deepseek"])}
    if provider_l == "openrouter" and cfg.get(
            "openrouter_deepseek_peak", True) \
            and "deepseek" in model_l and "free" not in model_l:
        applies = True
    mult = float(cfg.get("multiplier", 2.0))
    local_windows = []
    for start_s, end_s in windows:
        s = datetime.combine(utc.date(), _hhmm(start_s),
                             tzinfo=timezone.utc).astimezone(tz)
        e = datetime.combine(utc.date(), _hhmm(end_s),
                             tzinfo=timezone.utc).astimezone(tz)
        local_windows.append(f"{s:%H:%M}-{e:%H:%M}")
    warning = None
    if is_peak and applies and window_end:
        warning = (f"AVVISO COSTO ELEVATO DeepSeek peak x{mult:g} "
                   f"({tz_name} {', '.join(local_windows)} lun-ven; "
                   f"fine finestra {window_end.astimezone(tz):%H:%M})")
    return {
        "enabled": bool(cfg.get("enabled", True)),
        "is_peak": is_peak, "applies": applies,
        "provider": provider, "model": model,
        "multiplier": mult if is_peak and applies else 1.0,
        "action": str(cfg.get("action", "block")),
        "timezone": tz_name, "now_local": local.isoformat(),
        "now_utc": utc.isoformat(),
        "utc_windows": [f"{a}-{b}" for a, b in windows],
        "local_windows_today": local_windows,
        "window_end_local": window_end.astimezone(tz).isoformat()
        if window_end else None,
        "next_peak_local": next_peak.astimezone(tz).isoformat()
        if next_peak else None,
        "source": cfg.get("source"), "verified": cfg.get("verified"),
        "warning": warning,
    }


def codewhale_ban_status(policy: dict[str, Any],
                         now: str | datetime | None = None) -> dict[str, Any]:
    cfg = policy.get("codewhale_ban", {})
    tz_name = str(policy.get("peak_pricing", {}).get(
        "timezone", "Europe/Rome"))
    local = _parse_dt(now, tz_name)
    until = _parse_dt(str(cfg["until"]), tz_name) if cfg.get("until") else None
    active = bool(cfg.get("enabled", False) and until and local < until)
    return {"enabled": bool(cfg.get("enabled", False)), "active": active,
            "until": until.isoformat() if until else None,
            "reason": cfg.get("reason"),
            "warning": (f"DIVIETO CodeWhale fino a {until.isoformat() if until else '' } "
                        "(revoca solo operator)" if active else None)}


def cost_time_gate(policy: dict[str, Any], *, provider: str = "",
                   model: str = "", now: str | datetime | None = None,
                   allow_peak: bool = False,
                   revoke_ban: bool = False) -> dict[str, Any]:
    peak = peak_cost_status(policy, provider=provider, model=model, now=now)
    ban = codewhale_ban_status(policy, now=now)
    blocked, reasons = False, []
    if ban["active"] and not revoke_ban:
        blocked = True
        reasons.append(ban["warning"])
    if peak["is_peak"] and peak["applies"]:
        reasons.append(peak["warning"])
        if peak["action"] == "block" and not allow_peak:
            blocked = True
    return {"allowed": not blocked, "blocked": blocked,
            "reasons": [r for r in reasons if r],
            "peak": peak, "codewhale_ban": ban,
            "allow_peak": allow_peak, "revoke_ban": revoke_ban}

def load_policy(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path).expanduser() if path else DEFAULT_POLICY
    with p.open("rb") as f:
        policy = tomllib.load(f)
    if policy.get("schema") != "fangbridge.budget-policy/1":
        raise ValueError("schema budget-policy non supportato")
    if int(policy.get("phase_cache_miss_cap", 0)) <= 0:
        raise ValueError("phase_cache_miss_cap deve essere positivo")
    return policy


def redact(text: str) -> str:
    return _SECRET_RE.sub(r"\1=<redacted>", text)


def classify(prompt: str, requested: str = "auto",
             data_class: str = "internal") -> str:
    if data_class not in DATA_CLASSES:
        raise ValueError(f"data_class non valida: {data_class}")
    if requested != "auto":
        # explore public deve usare free tier, non Flash a pagamento.
        if requested == "explore" and data_class == "public":
            return "explore_public"
        return requested
    t = prompt.lower()
    if any(k in t for k in ("review", "revisione", "audit", "verifica finale")):
        return "review"
    if any(k in t for k in ("critico", "critical", "architettura",
                            "decisione", "sicurezza", "security")):
        return "critical"
    if any(k in t for k in ("esplora", "explore", "ricerca", "search",
                            "analizza", "leggi", "read-only", "sola lettura")):
        return "explore_public" if data_class == "public" else "explore"
    return "execute"


class BudgetLedger:
    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS budget_usage ("
            "id INTEGER PRIMARY KEY, ts REAL, phase TEXT, session TEXT, "
            "task_class TEXT, data_class TEXT, provider TEXT, model TEXT, "
            "input_tokens INTEGER, cache_hit INTEGER, cache_miss INTEGER, "
            "output_tokens INTEGER, reasoning_tokens INTEGER, outcome TEXT)")
        self.db.commit()
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def close(self) -> None:
        self.db.close()

    def phase_totals(self, phase: str) -> dict[str, int]:
        row = self.db.execute(
            "SELECT COUNT(*), COALESCE(SUM(input_tokens),0), "
            "COALESCE(SUM(cache_hit),0), COALESCE(SUM(cache_miss),0), "
            "COALESCE(SUM(output_tokens),0), "
            "COALESCE(SUM(reasoning_tokens),0) FROM budget_usage "
            "WHERE phase=?", (phase,)).fetchone()
        keys = ("runs", "input_tokens", "cache_hit", "cache_miss",
                "output_tokens", "reasoning_tokens")
        return dict(zip(keys, (int(x) for x in row)))

    def record_cumulative(self, *, phase: str, session: str,
                          task_class: str, data_class: str, provider: str,
                          model: str, usage: dict[str, int],
                          outcome: str) -> dict[str, int]:
        """Usage TUI cumulativo sessione: registra solo delta, no doppio."""
        totals = self.phase_totals(phase)
        delta = {k: max(0, int(usage.get(k, 0)) - int(totals.get(k, 0)))
                 for k in ("input_tokens", "cache_hit", "cache_miss",
                           "output_tokens", "reasoning_tokens")}
        if not any(delta.values()):
            return totals
        return self.record(phase=phase, session=session,
                           task_class=task_class, data_class=data_class,
                           provider=provider, model=model, usage=delta,
                           outcome=outcome)

    def record(self, *, phase: str, session: str, task_class: str,
               data_class: str, provider: str, model: str,
               usage: dict[str, int], outcome: str) -> dict[str, int]:
        self.db.execute(
            "INSERT INTO budget_usage VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (time.time(), phase, session, task_class, data_class, provider,
             model, usage.get("input_tokens", 0), usage.get("cache_hit", 0),
             usage.get("cache_miss", 0), usage.get("output_tokens", 0),
             usage.get("reasoning_tokens", 0), outcome))
        self.db.commit()
        return self.phase_totals(phase)


def extract_usage(obj: Any) -> dict[str, int] | None:
    """Trova usage annidato in eventi stream-json; normalizza cache miss."""
    found: list[dict[str, Any]] = []

    def walk(x: Any) -> None:
        if isinstance(x, dict):
            u = x.get("usage")
            if isinstance(u, dict) and any(
                    k in u for k in ("input_tokens", "prompt_tokens")):
                found.append(u)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(obj)
    if not found:
        return None
    u = found[-1]
    inp = int(u.get("input_tokens", u.get("prompt_tokens", 0)) or 0)
    hit = int(u.get("cache_hit_tokens",
                    u.get("prompt_cache_hit_tokens",
                          u.get("cache_hit", 0))) or 0)
    miss = u.get("cache_miss_tokens", u.get("prompt_cache_miss_tokens"))
    miss = int(miss) if miss is not None else max(0, inp - hit)
    return {
        "input_tokens": inp,
        "cache_hit": hit,
        "cache_miss": miss,
        "output_tokens": int(u.get("output_tokens",
                                   u.get("completion_tokens", 0)) or 0),
        "reasoning_tokens": int(u.get("reasoning_tokens", 0) or 0),
    }


class UsageAccumulator:
    """Aggrega usage CodeWhale senza doppio conteggio.

    Evidenza v2 2026-12-25: receipt=per-request, turn_usage=per-turno,
    metadata finale=cumulativo sessione. Priorita': metadata > somma
    turn_usage unici > somma receipt uniche > usage generico max.
    """

    def __init__(self) -> None:
        self.turns: dict[Any, dict[str, int]] = {}
        self.receipts: dict[str, dict[str, int]] = {}
        self.metadata: dict[str, int] | None = None
        self.generic: dict[str, int] | None = None
        self.turn_events: set[str] = set()
        self.tool_calls_observed = 0

    @staticmethod
    def _norm(u: dict[str, Any]) -> dict[str, int]:
        inp = int(u.get("input_tokens", u.get("prompt_tokens", 0)) or 0)
        hit = int(u.get("prompt_cache_hit_tokens",
                        u.get("cache_hit_tokens", u.get("cache_hit", 0))) or 0)
        miss = u.get("prompt_cache_miss_tokens", u.get("cache_miss_tokens"))
        return {"input_tokens": inp, "cache_hit": hit,
                "cache_miss": int(miss) if miss is not None else max(0, inp-hit),
                "output_tokens": int(u.get("output_tokens", 0) or 0),
                "reasoning_tokens": int(u.get("reasoning_tokens", 0) or 0)}

    def _count_tools(self, obj: Any) -> int:
        if isinstance(obj, dict):
            t = str(obj.get("type") or obj.get("event") or "")
            n = 1 if t in ("tool_call", "tool_use", "function_call") else 0
            return n + sum(self._count_tools(v) for v in obj.values())
        if isinstance(obj, list):
            return sum(self._count_tools(v) for v in obj)
        return 0

    def metrics(self) -> dict[str, Any]:
        return {"turns_observed": len(self.turn_events),
                "tool_calls_observed": self.tool_calls_observed,
                "semantics": "wrapper stream-json misurato; TUI interattiva "
                             "usa receipts/metrics CodeWhale, hook ledger "
                             "solo se payload usage presente; altrimenti UNKNOWN"}

    def add(self, event: Any) -> dict[str, int]:
        if isinstance(event, dict):
            self.tool_calls_observed += self._count_tools(event)
            if event.get("type") == "turn_usage":
                self.turn_events.add(
                    str(event.get("turn") or len(self.turn_events)))
                self.turns[event.get("turn", len(self.turns))] = self._norm(event)
            elif event.get("type") == "metadata" and isinstance(event.get("meta"), dict):
                meta = event["meta"]
                if "input_tokens" in meta:
                    self.metadata = self._norm(meta)
            elif event.get("type") == "provider_request_receipt":
                receipt = event.get("receipt") or {}
                usage = receipt.get("usage") if isinstance(receipt, dict) else None
                if isinstance(usage, dict):
                    key = str(receipt.get("request_id") or receipt.get("source_id")
                              or len(self.receipts))
                    self.receipts[key] = self._norm(usage)
            else:
                usage = extract_usage(event)
                if usage:
                    if self.generic is None:
                        self.generic = usage
                    else:
                        for k in self.generic:
                            self.generic[k] = max(self.generic[k], usage[k])
        return self.totals()

    def totals(self) -> dict[str, int]:
        if self.metadata is not None:
            return dict(self.metadata)
        rows = list(self.turns.values()) or list(self.receipts.values())
        if rows:
            return {k: sum(r[k] for r in rows) for k in rows[0]}
        return dict(self.generic or {"input_tokens": 0, "cache_hit": 0,
                                      "cache_miss": 0, "output_tokens": 0,
                                      "reasoning_tokens": 0})


COMPRESSION_MODES = ("auto", "never", "reversible")
DEFAULT_AUTOANALYSIS_SECTIONS = (
    "Verdetto", "Evidenze live", "Self-model", "Formalizzazione",
    "Tabella estensioni", "Scenari",
    "PASS / FAIL / BLOCKED / UNKNOWN", "Metriche",
    "Decisioni per il prossimo prompt", "Conferma finale")


def resolve_compression(policy: dict[str, Any], prompt: str, *,
                        prompt_source: str = "inline",
                        prompt_name: str = "",
                        override: str | None = None) -> tuple[str, str, str]:
    """Risolve compressione senza distruggere prompt-file/autoanalisi.

    Precedenza: override CLI esplicito > autoanalisi > prompt-file >
    config generale. ``reversible`` resta opt-in: la cache Fase72 e'
    volatile/in-process, quindi non e' un canale exact-retrieval per
    CodeWhale; per prompt-file/autoanalisi il default sicuro e' never.
    """
    cfg = policy.get("prompt_compression", {})
    markers = [str(x).lower() for x in cfg.get(
        "autoanalysis_markers",
        ["autoanalisi profonda", "prompt autoanalisi"])]
    haystack = f"{prompt_name}\n{prompt[:4000]}".lower()
    kind = "autoanalysis" if any(m in haystack for m in markers) else "generic"
    if override:
        mode, reason = override, "override CLI esplicito"
    elif kind == "autoanalysis":
        mode = str(cfg.get("autoanalysis_mode", "never"))
        reason = "autoanalisi: sezioni obbligatorie non comprimibili"
    elif prompt_source == "file":
        mode = str(cfg.get("prompt_file_mode", "never"))
        reason = "prompt-file: originale integrale di default"
    else:
        mode = str(cfg.get("mode", "auto"))
        reason = "config prompt_compression.mode"
    if mode not in COMPRESSION_MODES:
        raise ValueError(f"compression mode non valida: {mode}")
    return mode, kind, reason


def validate_required_sections(text: str,
                               sections: Iterable[str]) -> dict[str, Any]:
    """Checklist deterministica: ogni sezione deve comparire nel testo."""
    low = text.lower()
    required = [str(x) for x in sections if str(x).strip()]
    present = [x for x in required if x.lower() in low]
    missing = [x for x in required if x.lower() not in low]
    return {"ok": not missing, "required": required,
            "present": present, "missing": missing}


def report_body_fingerprint(path: str | Path) -> str | None:
    """Hash corpo report senza metriche wrapper: rileva report stale Fase142."""
    p = Path(path).expanduser()
    if not p.is_file():
        return None
    text = p.read_text(encoding="utf-8", errors="replace")
    body = text.split("<!-- fangbridge-wrapper-metrics -->", 1)[0].rstrip()
    return hashlib.sha256(body.encode()).hexdigest()


def validate_report_file(path: str | Path,
                         sections: Iterable[str],
                         previous_fingerprint: str | None = None) -> dict[str, Any]:
    p = Path(path).expanduser()
    if not p.is_file():
        return {"ok": False, "path": str(p), "exists": False,
                "required": list(sections), "present": [],
                "missing": list(sections)}
    text = p.read_text(encoding="utf-8", errors="replace")
    out = validate_required_sections(text, sections)
    fingerprint = report_body_fingerprint(p)
    stale = bool(previous_fingerprint and fingerprint == previous_fingerprint)
    out.update({"path": str(p), "exists": True, "chars": len(text),
                "sha256": hashlib.sha256(text.encode()).hexdigest(),
                "body_fingerprint": fingerprint,
                "previous_fingerprint": previous_fingerprint,
                "stale": stale})
    if stale:
        out["ok"] = False
        out["reason"] = "report stale: corpo invariato da prima del run"
    return out


def estimate_cost_usd(policy: dict[str, Any], *, provider: str, model: str,
                      usage: dict[str, int],
                      peak_multiplier: float = 1.0) -> dict[str, Any]:
    """Stima costo da pricing config; UNKNOWN se modello non tariffato."""
    pricing = policy.get("pricing", {}).get(model)
    if not isinstance(pricing, dict):
        return {"estimated_usd": None, "pricing_model": model,
                "peak_multiplier": peak_multiplier,
                "reason": "pricing non in config: costo UNKNOWN"}
    miss = int(usage.get("cache_miss", 0))
    hit = int(usage.get("cache_hit", 0))
    out = int(usage.get("output_tokens", 0))
    usd = (miss * float(pricing.get("cache_miss", 0))
           + hit * float(pricing.get("cache_hit", 0))
           + out * float(pricing.get("output", 0))) / 1_000_000
    usd *= float(peak_multiplier or 1.0)
    return {"estimated_usd": round(usd, 6), "pricing_model": model,
            "provider": provider, "peak_multiplier": peak_multiplier,
            "rates_usd_per_1m": pricing,
            "basis": "stream-json cache_miss/cache_hit/output; stima non fattura"}


WRAPPER_METRICS_MARKER = "<!-- fangbridge-wrapper-metrics -->"


def append_wrapper_metrics(path: str | Path, *, plan: Plan,
                           usage: dict[str, int], metrics: dict[str, Any],
                           elapsed_s: float, cost: dict[str, Any],
                           stopped: bool, stop_reasons: list[str],
                           compression: dict[str, Any]) -> dict[str, Any]:
    """Appende metriche autoritative wrapper al report (idempotente).

    Il modello puo' sottostimare token/costo: questa sezione, generata
    dal wrapper da stream-json, prevale sulla sezione Metriche del
    report. Sostituisce un blocco precedente con stesso marker.
    """
    p = Path(path).expanduser()
    if not p.is_file():
        return {"ok": False, "path": str(p), "reason": "report assente"}
    text = p.read_text(encoding="utf-8", errors="replace")
    if WRAPPER_METRICS_MARKER in text:
        text = text.split(WRAPPER_METRICS_MARKER, 1)[0].rstrip() + "\n"
    cost_usd = cost.get("estimated_usd")
    block = (
        f"\n{WRAPPER_METRICS_MARKER}\n"
        "## Metriche wrapper (autoritative)\n\n"
        f"- provider/model/reasoning: {plan.provider}/{plan.model}/"
        f"{plan.reasoning}\n"
        f"- turni osservati: {metrics.get('turns_observed')} "
        f"(max {plan.max_turns}); tool totali osservati: "
        f"{metrics.get('tool_calls_observed')} "
        f"(max {plan.max_total_tool_calls})\n"
        f"- input/cache-hit/cache-miss/output/reasoning: "
        f"{usage.get('input_tokens')}/{usage.get('cache_hit')}/"
        f"{usage.get('cache_miss')}/{usage.get('output_tokens')}/"
        f"{usage.get('reasoning_tokens')}\n"
        f"- cap cache-miss {plan.cap_cache_miss}; target output "
        f"{plan.target_output_tokens}; cap output {plan.max_output_tokens}\n"
        f"- elapsed_s: {elapsed_s:.2f}; stopped: {stopped}; "
        f"stop_reasons: {stop_reasons}\n"
        f"- compressione: mode={compression.get('mode')} "
        f"chars {compression.get('chars_in')}->{compression.get('chars_out')} "
        f"exact_original={compression.get('exact_original')}\n"
        f"- costo stimato USD: "
        f"{cost_usd if cost_usd is not None else 'UNKNOWN'} "
        f"(peak x{cost.get('peak_multiplier')}; {cost.get('basis', cost.get('reason', ''))})\n")
    p.write_text(text.rstrip() + "\n" + block, encoding="utf-8")
    return {"ok": True, "path": str(p), "cost": cost,
            "usage": usage, "metrics": metrics}


def enforcement_reasons(plan: Plan, usage: dict[str, int],
                        metrics: dict[str, Any]) -> list[str]:
    """Stop wrapper a usage/eventi osservati; overshoot resta possibile."""
    reasons = []
    if (plan.task_class != "explore_public"
            and usage.get("cache_miss", 0) >= plan.remaining_cache_miss
            and plan.remaining_cache_miss > 0):
        reasons.append("cache_miss_cap")
    if (plan.max_output_tokens is not None
            and usage.get("output_tokens", 0) > plan.max_output_tokens):
        reasons.append("output_tokens_cap")
    if int(metrics.get("turns_observed", 0)) > plan.max_turns:
        reasons.append("max_turns")
    if (plan.max_total_tool_calls is not None
            and int(metrics.get("tool_calls_observed", 0))
            > plan.max_total_tool_calls):
        reasons.append("max_total_tool_calls")
    return reasons


def make_plan(policy: dict[str, Any], *, phase: str, prompt: str,
              task_class: str = "auto", data_class: str = "internal",
              used_cache_miss: int = 0, override: bool = False,
              cap_override: int | None = None,
              max_turns_override: int | None = None,
              max_tool_calls_override: int | None = None,
              prompt_source: str = "inline", prompt_name: str = "",
              compression_mode: str | None = None,
              required_sections: Iterable[str] | None = None,
              max_output_tokens: int | None = None,
              max_total_tool_calls: int | None = None) -> Plan:
    cls = classify(prompt, task_class, data_class)
    classes = policy["classes"]
    if cls not in classes:
        raise ValueError(f"task_class sconosciuta: {cls}")
    # Public explore puo' usare free; internal/secret mai provider trial.
    if data_class != "public" and cls == "explore_public":
        cls = "explore"
    if data_class == "secret" and cls == "explore":
        cls = "execute"  # SECRET solo Pro, mai Flash/free
    cfg = classes[cls]
    if data_class not in cfg.get("data_classes", []):
        raise ValueError(f"{cls} non ammessa per data_class={data_class}")
    comp_mode, prompt_kind, comp_reason = resolve_compression(
        policy, prompt, prompt_source=prompt_source,
        prompt_name=prompt_name, override=compression_mode)
    comp_cfg = policy.get("prompt_compression", {})
    default_cap = (int(comp_cfg.get("autoanalysis_cap_cache_miss", 35000))
                   if prompt_kind == "autoanalysis"
                   else int(policy["phase_cache_miss_cap"]))
    cap = int(cap_override or default_cap)
    remaining = max(0, cap - used_cache_miss)
    ratio = remaining / cap if cap else 0.0
    # Scala dinamica: sotto 30% residuo riduci turn/tool/output/reasoning.
    if ratio >= 0.70:
        scale = 1.0
    elif ratio >= 0.30:
        scale = 0.75
    elif ratio > 0:
        scale = 0.50
    else:
        scale = 0.0
    reasoning = str(cfg["reasoning"])
    if scale <= 0.50 and reasoning == "high" and cls not in ("critical",):
        reasoning = "low"
    allowed = override or remaining > 0 or cls == "explore_public"
    reason = ("override operator" if override else
              "cap fase esaurito: checkpoint + sessione fresca/fase nuova "
              "o explore_public" if not allowed else "entro cap fase")
    return Plan(
        phase=phase, task_class=cls, data_class=data_class,
        provider=str(cfg["provider"]), model=str(cfg["model"]),
        reasoning=reasoning,
        max_turns=max(1, int(max_turns_override)) if max_turns_override
        else int(comp_cfg.get("autoanalysis_max_turns", 6))
        if prompt_kind == "autoanalysis"
        else max(1, round(int(cfg["max_turns"]) * scale)) if scale else 1,
        max_tool_calls=max(1, int(max_tool_calls_override))
        if max_tool_calls_override
        else max(1, round(int(cfg["max_tool_calls"]) * scale)) if scale else 1,
        tool_output_chars=max(1000, round(int(cfg["tool_output_chars"]) * scale))
        if scale else 1000,
        cap_cache_miss=cap, used_cache_miss=used_cache_miss,
        remaining_cache_miss=remaining, scale=scale,
        fresh_session=bool(policy.get("fresh_session_per_phase", True)),
        compress_prompt=(comp_mode != "never" and len(prompt) >= int(
            policy.get("compress_prompt_chars", 12000))),
        allowed=allowed, reason=reason,
        compression_mode=comp_mode, compression_reason=comp_reason,
        prompt_source=prompt_source, prompt_kind=prompt_kind,
        required_sections=tuple(required_sections) if required_sections
        else (tuple(comp_cfg.get("required_sections",
                                 DEFAULT_AUTOANALYSIS_SECTIONS))
              if prompt_kind == "autoanalysis" else ()),
        max_output_tokens=(max_output_tokens if max_output_tokens is not None
                           else int(comp_cfg.get(
                               "autoanalysis_max_output_tokens", 12000))
                           if prompt_kind == "autoanalysis" else None),
        target_output_tokens=(int(comp_cfg.get(
            "autoanalysis_target_output_tokens", 8000))
            if prompt_kind == "autoanalysis" else None),
        max_total_tool_calls=(max_total_tool_calls
                              if max_total_tool_calls is not None
                              else int(comp_cfg.get(
                                  "autoanalysis_max_total_tool_calls", 8))
                              if prompt_kind == "autoanalysis" else None))


def budget_instruction(plan: Plan) -> str:
    return (
        "[Budget FangBridge Fase77] Sessione fresca di fase; core-lite 3; "
        f"cap cache-miss fase {plan.cap_cache_miss}, residuo "
        f"{plan.remaining_cache_miss}; max {plan.max_turns} turni, "
        f"{plan.max_tool_calls} tool/turno (limite CodeWhale), "
        f"max {plan.max_total_tool_calls} tool totali, target output "
        f"{plan.target_output_tokens} cap {plan.max_output_tokens}, "
        f"output tool mirati "
        f"<={plan.tool_output_chars} caratteri; grep/chunk, niente file "
        "interi; checkpoint compatto a fine micro-step; se budget basso "
        "fermati e consegna stato, non allargare contesto.")


def maybe_compress(prompt: str, plan: Plan) -> tuple[str, dict[str, Any]]:
    """Comprime solo se ammesso e senza perdere sezioni obbligatorie.

    ``never`` restituisce byte-exact l'originale. ``reversible`` verifica
    exact retrieval in-process; se la vista perde una sezione richiesta,
    rifiuta la compressione e invia l'originale (fail-closed sul senso,
    non sul budget). Nessun fallback head/tail distruttivo.
    """
    meta: dict[str, Any] = {
        "compressed": False, "mode": plan.compression_mode,
        "reason": plan.compression_reason, "prompt_kind": plan.prompt_kind,
        "prompt_source": plan.prompt_source, "chars_in": len(prompt),
        "chars_out": len(prompt),
        "sha256_in": hashlib.sha256(prompt.encode()).hexdigest(),
        "required_sections": validate_required_sections(
            prompt, plan.required_sections)}
    if not plan.compress_prompt:
        meta["exact_original"] = True
        return prompt, meta
    try:
        from fangbridge.context_compression import ReversibleCompressor
        comp = ReversibleCompressor(head_lines=40)
        view = comp.compress(prompt)
        exact = comp.retrieve(view.handle) == prompt
        text = (view.view + "\n\n[Nota budget: prompt lungo compresso "
                "Fase72; exact retrieval verificata in-process, "
                "originale non inviato.]")
        sections = validate_required_sections(text, plan.required_sections)
        if not exact or not sections["ok"]:
            meta.update({"compression_refused": True,
                         "exact_retrieval_verified": exact,
                         "compressed_required_sections": sections,
                         "exact_original": True})
            return prompt, meta
        meta.update({"compressed": True, "chars_out": len(text),
                     "saved_pct_est": view.saved_pct_est,
                     "handle": view.handle,
                     "exact_retrieval_verified": True,
                     "compressed_required_sections": sections})
        return text, meta
    except Exception as exc:
        meta.update({"compression_refused": True,
                     "error": type(exc).__name__, "exact_original": True})
        return prompt, meta


def write_checkpoint(policy: dict[str, Any], plan: Plan, *,
                     prompt: str, outcome: str,
                     totals: dict[str, int],
                     summary: str = "") -> Path:
    directory = Path(policy["checkpoint_dir"]).expanduser()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    safe_phase = re.sub(r"[^A-Za-z0-9_.-]+", "-", plan.phase)[:80]
    path = directory / f"{safe_phase}.md"
    max_chars = int(policy.get("checkpoint_max_chars", 4000))
    body = (
        f"# Checkpoint budget {plan.phase}\n\n"
        f"- ts: {time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n"
        f"- task/data: {plan.task_class}/{plan.data_class}\n"
        f"- provider/model: {plan.provider}/{plan.model}\n"
        f"- outcome: {outcome}\n"
        f"- prompt_sha256: {hashlib.sha256(prompt.encode()).hexdigest()}\n"
        f"- totals: {json.dumps(totals, sort_keys=True)}\n"
        f"- cap/residuo: {plan.cap_cache_miss}/{plan.remaining_cache_miss}\n")
    if summary:
        body += "\n## Summary\n\n" + redact(summary)[:max_chars] + "\n"
    path.write_text(body[:max_chars + 1000], encoding="utf-8")
    os.chmod(path, 0o600)
    return path


def write_alert(policy: dict[str, Any], plan: Plan,
                totals: dict[str, int]) -> dict[str, Any] | None:
    used = totals.get("cache_miss", 0)
    ratio = used / plan.cap_cache_miss if plan.cap_cache_miss else 1.0
    crossed = [r for r in policy.get("warn_ratios", [0.7, 0.9, 1.0])
               if ratio >= float(r)]
    if not crossed:
        return None
    alert = {"phase": plan.phase, "ratio": round(ratio, 4),
             "threshold": max(crossed), "cache_miss": used,
             "cap": plan.cap_cache_miss, "ts": time.time(),
             "action": "checkpoint + sessione fresca" if ratio < 1
             else "stop fase / override operator / explore_public"}
    path = Path(policy["alert_path"]).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(alert, sort_keys=True), encoding="utf-8")
    os.chmod(path, 0o600)
    return alert


def core_lite_enabled(mcp_path: str | Path) -> list[str]:
    data = json.loads(Path(mcp_path).expanduser().read_text(encoding="utf-8"))
    servers = data.get("servers") or data.get("mcpServers") or {}
    return sorted(k for k, v in servers.items()
                  if isinstance(v, dict) and not v.get("disabled", False))


def build_command(plan: Plan, prompt: str, *, codewhale: str = "codewhale",
                  permission_mode: str = "plan",
                  extra: Iterable[str] = ()) -> list[str]:
    # State dir approvata Fase139: solo ledger FangBridge 600, nessun
    # segreto. --add-dir la rende scrivibile in workspace-write; sandbox
    # esplicita salvo full-access scelto da operator.
    state_dir = str(Path.home() / ".local" / "state" / "fangbridge" / "lazy-executor")
    sandbox = ([] if permission_mode == "full-access"
               else ["--sandbox", "workspace-write"])
    cmd = [codewhale, "--provider", plan.provider, "--model", plan.model,
           "exec", "--output-format", "stream-json",
           "--reasoning-effort", plan.reasoning,
           "--max-turns", str(plan.max_turns),
           "--max-tool-calls", str(plan.max_tool_calls),
           "--permission-mode", permission_mode, "--hooks",
           "--add-dir", state_dir, *sandbox,
           "--append-system-prompt", budget_instruction(plan),
           *extra, prompt]
    return cmd
