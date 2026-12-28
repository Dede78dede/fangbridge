"""Fase233 onboarding provider EU/anonimi: trial timer + coda notturna.

Stato fuori repo 700/600. Regolo: il timer parte solo dopo signup operator
e chiave presente, mai auto-paid. Pollinations: solo PUBLIC pubblicabile,
task lenti processati dalla manutenzione daily esistente (04:30), pacing
45s e cap 100/giorno; coda vuota = nessuna rete. AI Horde non e qui:
scartata per prompt su macchine di volontari.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from fangbridge.provider_shadow import build_request, parse_response

DEFAULT_STATE = Path("~/.local/state/fangbridge/provider-onboarding.json").expanduser()
POLLINATIONS_DAILY_CAP = 100
POLLINATIONS_SPACING_S = 45.0
POLLINATIONS_MAX_PROMPT_CHARS = 16000
REGOLO_TRIAL_DAYS = 30
REGOLO_DAILY_TOKEN_CAP = 1000000


def _now(now: datetime | None = None) -> datetime:
    value = now or datetime.now(timezone.utc)
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _empty() -> dict[str, Any]:
    return {"schema": "fangbridge.provider-onboarding/1", "trials": {},
            "pollinations_queue": [], "pollinations_results": [],
            "pollinations_daily": {}}


def load_state(path: Path | str | None = None) -> dict[str, Any]:
    p = Path(path).expanduser() if path else DEFAULT_STATE
    if not p.is_file():
        return _empty()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _empty()
    base = _empty()
    base.update(data if isinstance(data, dict) else {})
    return base


def save_state(state: dict[str, Any], path: Path | str | None = None) -> Path:
    p = Path(path).expanduser() if path else DEFAULT_STATE
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(p.parent, 0o700)
    except OSError:
        pass
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)
    os.chmod(p, 0o600)
    return p


def start_trial(provider: str = "regolo", *, operator_ok: bool = False,
                key_present: bool = False, now: datetime | None = None,
                state_path: Path | str | None = None) -> dict[str, Any]:
    """Avvia il timer una sola volta; un secondo start non lo resetta."""
    if provider != "regolo":
        raise ValueError("trial timer supportato solo per regolo")
    if not operator_ok:
        return {"provider": provider, "status": "blocked",
                "reason": "serve conferma operator dopo signup"}
    if not key_present:
        return {"provider": provider, "status": "blocked",
                "reason": "REGOLO_API_KEY assente nella fonte segreti"}
    state = load_state(state_path)
    existing = (state.get("trials") or {}).get(provider)
    if existing:
        return {**trial_status(provider, now=now, state_path=state_path),
                "already_started": True, "reset": False}
    started = _now(now)
    expires = started + timedelta(days=REGOLO_TRIAL_DAYS)
    state.setdefault("trials", {})[provider] = {
        "started_at": started.isoformat(), "expires_at": expires.isoformat(),
        "trial_days": REGOLO_TRIAL_DAYS,
        "daily_token_cap": REGOLO_DAILY_TOKEN_CAP,
        "alert_days_before": [7, 1, 0], "auto_paid": False,
        "stop_rule": "alla scadenza stop eval; nessuna carta/top-up senza gate operator",
    }
    save_state(state, state_path)
    return trial_status(provider, now=started, state_path=state_path)


def trial_status(provider: str = "regolo", *, now: datetime | None = None,
                 state_path: Path | str | None = None) -> dict[str, Any]:
    state = load_state(state_path)
    trial = (state.get("trials") or {}).get(provider)
    if not trial:
        return {"provider": provider, "status": "not_started",
                "trial_days": REGOLO_TRIAL_DAYS, "auto_paid": False,
                "next": "signup operator, chiave file600, poi start --operator-ok"}
    current = _now(now)
    expires = datetime.fromisoformat(str(trial["expires_at"]))
    seconds = (expires - current).total_seconds()
    days_remaining = max(0, int((seconds + 86399) // 86400)) if seconds > 0 else 0
    if seconds <= 0:
        status = "expired"
    elif days_remaining <= 7:
        status = "alert"
    else:
        status = "active"
    return {"provider": provider, "status": status,
            "started_at": trial.get("started_at"),
            "expires_at": trial.get("expires_at"),
            "days_remaining": days_remaining,
            "daily_token_cap": trial.get("daily_token_cap"),
            "alert_days_before": trial.get("alert_days_before", [7, 1, 0]),
            "auto_paid": False,
            "action": ("stop: trial scaduto, nessun auto-paid" if status == "expired"
                       else "usa finestra trial PUBLIC shadow" if status == "alert"
                       else "trial attivo PUBLIC shadow")}


def enqueue_pollinations(prompt: str, *, data_class: str = "public_publishable",
                         now: datetime | None = None,
                         state_path: Path | str | None = None) -> dict[str, Any]:
    text = prompt.strip()
    if data_class != "public_publishable":
        raise ValueError("Pollinations solo public_publishable")
    if not text:
        raise ValueError("prompt vuoto")
    if len(text) > POLLINATIONS_MAX_PROMPT_CHARS:
        raise ValueError("prompt oltre 16000 caratteri")
    lowered = text.lower()
    if any(marker in lowered for marker in
           ("api_key", "api key", "private key", "password", "secret")):
        raise ValueError("possibile segreto nel prompt: rifiutato")
    created = _now(now)
    item = {"id": hashlib.sha256(
                (created.isoformat() + "\0" + text).encode()).hexdigest()[:16],
            "prompt": text, "data_class": data_class,
            "created_at": created.isoformat(), "status": "queued"}
    state = load_state(state_path)
    state.setdefault("pollinations_queue", []).append(item)
    save_state(state, state_path)
    return {"queued": True, "id": item["id"],
            "queue_len": len(state["pollinations_queue"]),
            "data_class": data_class}


def queue_status(state_path: Path | str | None = None) -> dict[str, Any]:
    state = load_state(state_path)
    return {"provider": "pollinations", "state": "shadow",
            "data_scope": "public_publishable",
            "queue_len": len(state.get("pollinations_queue") or []),
            "results": len(state.get("pollinations_results") or []),
            "daily": state.get("pollinations_daily") or {},
            "limits": {"spacing_s": POLLINATIONS_SPACING_S,
                       "daily_cap": POLLINATIONS_DAILY_CAP,
                       "max_prompt_chars": POLLINATIONS_MAX_PROMPT_CHARS,
                       "max_output_tokens": 1500}}


def _default_transport(req: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        req["url"], data=json.dumps(req["body"]).encode(),
        headers={"Content-Type": "application/json",
                 "User-Agent": "curl/8.5.0"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=90) as resp:
            payload = json.loads(resp.read().decode())
            return {"status": resp.status, **parse_response("pollinations", payload)}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode(errors="ignore")[:300]
        return {"status": exc.code, "ok": False, "content": "",
                "usage": {}, "error": raw,
                "retry_after": exc.headers.get("Retry-After")}


def run_pollinations_night(*, transport: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
                           max_items: int = 3,
                           spacing_s: float = POLLINATIONS_SPACING_S,
                           now: datetime | None = None,
                           sleep: Callable[[float], None] = time.sleep,
                           state_path: Path | str | None = None) -> dict[str, Any]:
    """Processa pochi task lenti; mai x402/pagato, mai retry cieco."""
    state = load_state(state_path)
    queue = list(state.get("pollinations_queue") or [])
    if not queue:
        return {"provider": "pollinations", "status": "skipped",
                "reason": "coda vuota: nessuna rete", "processed": 0}
    current = _now(now)
    day = current.date().isoformat()
    daily = dict(state.get("pollinations_daily") or {})
    used = int(daily.get(day) or 0)
    budget = max(0, min(max_items, POLLINATIONS_DAILY_CAP - used))
    if budget == 0:
        return {"provider": "pollinations", "status": "skipped",
                "reason": "cap giornaliero locale raggiunto", "processed": 0,
                "queue_len": len(queue)}
    call = transport or _default_transport
    processed = 0
    stopped = None
    while queue and processed < budget:
        if processed:
            sleep(spacing_s)
        item = queue[0]
        started = time.perf_counter()
        try:
            req = build_request("pollinations", str(item["prompt"]),
                                stream=False, max_tokens=1500)
            result = call(req)
            status = int(result.get("status") or (200 if result.get("ok") else 0))
            ok = bool(result.get("ok")) and status == 200
            error = result.get("error")
        except Exception as exc:  # outcome ignoto: niente retry cieco
            status, ok = 0, False
            result = {"content": "", "usage": {}}
            error = f"outcome_unknown:{type(exc).__name__}"
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        if status in (402, 429):
            stopped = f"http_{status}_free_limit"
            item["last_error"] = stopped
            item["retry_after"] = result.get("retry_after")
            break
        queue.pop(0)
        processed += 1
        used += 1
        state.setdefault("pollinations_results", []).append({
            "id": item.get("id"), "ok": ok, "status": status,
            "content": str(result.get("content") or "")[:6000],
            "usage": result.get("usage") or {}, "error": error,
            "latency_ms": latency_ms, "completed_at": _now(now).isoformat(),
            "data_class": "public_publishable"})
    daily[day] = used
    state["pollinations_queue"] = queue
    state["pollinations_daily"] = daily
    state["pollinations_results"] = list(state.get("pollinations_results") or [])[-100:]
    save_state(state, state_path)
    return {"provider": "pollinations",
            "status": "stopped" if stopped else "ok",
            "reason": stopped, "processed": processed,
            "queue_len": len(queue), "daily_used": used,
            "daily_cap": POLLINATIONS_DAILY_CAP}


def maintenance_check(*, transport: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
                      max_items: int = 3,
                      spacing_s: float = POLLINATIONS_SPACING_S,
                      now: datetime | None = None,
                      sleep: Callable[[float], None] = time.sleep,
                      state_path: Path | str | None = None) -> dict[str, Any]:
    return {"regolo_trial": trial_status("regolo", now=now, state_path=state_path),
            "pollinations_night": run_pollinations_night(
                transport=transport, max_items=max_items, spacing_s=spacing_s,
                now=now, sleep=sleep, state_path=state_path)}
