"""Wiring manutenzione daily -> FreePool (Fase 52b, reversibile).

Consuma il free-pool SOLO via alias ``maintenance`` con ``data_class=PUBLIC``,
su un ledger persistente fuori repo (``~/.local/state/fangbridge/
free-pool-ledger.sqlite3``, 0600). Mai fallback a pagamento: il pool seleziona
esclusivamente provider ``free=true`` (invariante §2.1) e la config rifiuta
``paid_fallback=true``. Segreti risolti per NOME (mai valori) dal chiamante
tramite il wrapper esistente ``fangbridge_secrets``; qui si legge solo
``os.environ`` per nome via ``_env_value`` del trasporto.

Reversibilità: se la config ha ``enabled=false`` il passo non chiama nulla e
non crea il ledger (skip+log). Il gate ``max 1/giorno`` è difensivo: se esiste
già una chiamata ``maintenance`` nel giorno locale corrente, salta senza nuova
chiamata. ``outcome`` registrato per ogni chiamata: successo -> ``unused``
(risposta ricevuta ma non consumata), errore -> ``error`` (nessuna riga
``unknown`` residua su alias maintenance).
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fangbridge.free_pool import (
    Alias,
    ChatRequest,
    DataClass,
    FreePool,
    Ledger,
    NoFreeProvider,
    Outcome,
    load_config,
)

DEFAULT_LEDGER = Path("~/.local/state/fangbridge/free-pool-ledger.sqlite3").expanduser()

# Smoke minimalista: prompt pubblico, max_tokens ridotti (quota free).
SMOKE_MESSAGES: tuple[dict[str, str], ...] = ({"role": "user", "content": "Rispondi solo con: OK"},)


def _local_midnight_utc_iso(now: datetime) -> str:
    """Mezzanotte locale (inizio giorno) espressa in ISO UTC, per il gate 1/giorno."""
    local = now.astimezone()
    start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return start.astimezone(timezone.utc).isoformat()


def _already_ran_today(ledger: Ledger, now: datetime) -> bool:
    cutoff = _local_midnight_utc_iso(now)
    row = ledger.db.execute(
        "SELECT COUNT(*) FROM calls WHERE alias=? AND ts>=?",
        (Alias.MAINTENANCE.value, cutoff)).fetchone()
    return bool(row and row[0] > 0)


def _mark_unknown_as_error(ledger: Ledger) -> None:
    """Nessuna riga ``unknown`` residua su alias maintenance (§ outcome 100%)."""
    ledger.db.execute(
        "UPDATE calls SET outcome=? WHERE alias=? AND outcome='unknown'",
        (Outcome.FAILURE_ERROR.value, Alias.MAINTENANCE.value))
    ledger.db.commit()


def run_maintenance_pool(
    config_path: str | os.PathLike[str] | None = None,
    ledger_path: str | os.PathLike[str] | None = None,
    transport: Callable[..., tuple[int | None, dict[str, Any]]] | None = None,
    clock: Callable[[], float] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Esegue la chiamata daily di osservazione. Ritorna un dict esito.

    ``status``: ``ok`` (chiamata riuscita, outcome registrato), ``skipped``
    (pool off / già eseguita oggi / nessun provider free eleggibile), oppure
    ``error`` (eccezione inattesa). Non solleva mai per rete: il caller logga
    e prosegue la manutenzione.
    """
    cfg = load_config(config_path) if config_path is not None else load_config()
    if not cfg.enabled:
        return {"status": "skipped", "reason": "free-pool disabled (enabled=false)"}

    path = Path(ledger_path) if ledger_path is not None else DEFAULT_LEDGER
    path = path.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

    clk: Callable[[], float] = clock if clock is not None else time.time
    now_dt = now if now is not None else datetime.now().astimezone()

    ledger = Ledger(path=str(path), now=clk)
    try:
        if _already_ran_today(ledger, now_dt):
            return {"status": "skipped", "reason": "maintenance già eseguita oggi (max 1/giorno)"}

        pool = FreePool(aliases=cfg.aliases, providers=cfg.providers,
                        ledger=ledger, transport=transport, clock=clk,
                        enabled=True)
        req = ChatRequest(alias=Alias.MAINTENANCE, messages=SMOKE_MESSAGES,
                          data_class=DataClass.PUBLIC, max_tokens=8,
                          purpose="manutenzione-daily")
        try:
            res = pool.chat(req)
        except NoFreeProvider as e:
            _mark_unknown_as_error(ledger)
            return {"status": "skipped",
                    "reason": f"nessun provider free eleggibile: {e}"}

        outcome = Outcome.SUCCESS_UNUSED if res.text else Outcome.FAILURE_QUALITY
        pool.record_outcome(res.call_id, outcome)
        return {
            "status": "ok",
            "call_id": res.call_id,
            "provider": res.provider,
            "model": res.model,
            "outcome": outcome.value,
            "tokens_in": res.tokens_in,
            "tokens_out": res.tokens_out,
            "latency_ms": res.latency_ms,
        }
    finally:
        ledger.close()
