"""Ledger SQLite del free-pool (contratto §5.3) + circuit breaker.

Solo metadati (mai prompt/risposte/segreti/contenuti internal). File fuori repo
con permessi 600. Scritture in transazione; un fallimento del ledger non deve
bloccare la chiamata (il chiamante logga warning e prosegue).
"""
from __future__ import annotations

import contextlib
import os
import sqlite3
import time
from datetime import datetime, timezone
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    id            INTEGER PRIMARY KEY,
    ts            TEXT    NOT NULL,
    provider      TEXT    NOT NULL,
    model         TEXT    NOT NULL,
    alias         TEXT    NOT NULL,
    data_class    TEXT    NOT NULL CHECK (data_class IN ('public','internal')),
    tokens_in     INTEGER,
    tokens_out    INTEGER,
    neurons       REAL,
    status        INTEGER,
    latency_ms    INTEGER,
    outcome       TEXT    NOT NULL DEFAULT 'unknown',
    error_kind    TEXT
);
CREATE INDEX IF NOT EXISTS idx_calls_provider_ts ON calls (provider, ts);
CREATE TABLE IF NOT EXISTS breakers (
    provider      TEXT PRIMARY KEY,
    open_until    TEXT NOT NULL
);
"""

BREAKER_429 = 900          # rate/auth: 15 min
BREAKER_402 = 3600         # payment/gone: 1 h


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()


class Ledger:
    """Archivio chiamate + stato breaker su SQLite.

    `now` è una callable che restituisce secondi epoch (iniettabile nei test per
    determinismo, mai sleep reali).
    """

    def __init__(self, path: str = ":memory:", now: Any = None) -> None:
        self.path = path
        self._now = now if now is not None else time.time
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)
        if path != ":memory:":
            with contextlib.suppress(OSError):
                os.chmod(path, 0o600)

    def record(self, provider: str, model: str, alias: str, data_class: str,
               tokens_in: int | None = None, tokens_out: int | None = None,
               neurons: float | None = None,
               status: int | None = None, latency_ms: int | None = None,
               error_kind: str | None = None, outcome: str = "unknown",
               ts: float | None = None) -> int:
        ts_iso = _iso(ts if ts is not None else self._now())
        cur = self.db.execute(
            "INSERT INTO calls(ts,provider,model,alias,data_class,tokens_in,"
            "tokens_out,neurons,status,latency_ms,outcome,error_kind) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (ts_iso, provider, model, alias, data_class, tokens_in, tokens_out,
             neurons, status, latency_ms, outcome, error_kind))
        self.db.commit()
        rid = cur.lastrowid
        assert rid is not None, "INSERT deve restituire lastrowid"
        return rid

    def set_outcome(self, call_id: int, outcome: str) -> None:
        self.db.execute("UPDATE calls SET outcome=? WHERE id=?", (outcome, call_id))
        self.db.commit()

    def window(self, provider: str, seconds: int) -> tuple[int, int]:
        """(numero chiamate, somma token) nello scorso `seconds`, solo status 200."""
        cutoff = _iso(self._now() - seconds)
        row = self.db.execute(
            "SELECT COUNT(*), COALESCE(SUM(COALESCE(tokens_in,0)+COALESCE(tokens_out,0)),0) "
            "FROM calls WHERE provider=? AND ts>? AND status=200",
            (provider, cutoff)).fetchone()
        return int(row[0]), int(row[1])

    def neurons_window(self, provider: str, seconds: int) -> float:
        """Somma Neurons misurati (solo status 200) nello scorso `seconds`.

        Cloudflare Workers AI: se l'API non espone i Neurons, il valore resta 0
        e la quota Neurons è applicata per stima dichiarata (quota token + tetto
        giornaliero), non come somma reale.
        """
        cutoff = _iso(self._now() - seconds)
        row = self.db.execute(
            "SELECT COALESCE(SUM(neurons),0) FROM calls "
            "WHERE provider=? AND ts>? AND status=200",
            (provider, cutoff)).fetchone()
        return float(row[0])

    def open_breaker(self, provider: str, cooldown_s: int) -> None:
        until = _iso(self._now() + cooldown_s)
        self.db.execute(
            "INSERT INTO breakers(provider, open_until) VALUES(?,?) "
            "ON CONFLICT(provider) DO UPDATE SET open_until=excluded.open_until",
            (provider, until))
        self.db.commit()

    def breaker_open(self, provider: str) -> bool:
        row = self.db.execute(
            "SELECT open_until FROM breakers WHERE provider=?", (provider,)).fetchone()
        return bool(row and row[0] > _iso(self._now()))

    def stats(self, since_days: int = 14) -> dict[str, object]:
        cutoff = _iso(self._now() - since_days * 86400)
        rows = self.db.execute(
            "SELECT provider, outcome, COUNT(*), "
            "COALESCE(SUM(COALESCE(tokens_in,0)+COALESCE(tokens_out,0)),0) "
            "FROM calls WHERE ts>? GROUP BY provider, outcome ORDER BY provider",
            (cutoff,)).fetchall()
        out: dict[str, object] = {}
        for provider, outcome, n, tok in rows:
            out.setdefault(str(provider), {})[str(outcome)] = {"calls": n, "tokens": tok}  # type: ignore[index]
        return out


    def provider_health(self, since_days: int = 14) -> dict[str, dict[str, object]]:
        cutoff = _iso(self._now() - since_days * 86400)
        rows = self.db.execute(
            "SELECT provider,status,outcome,latency_ms,"
            "COALESCE(tokens_in,0)+COALESCE(tokens_out,0) FROM calls WHERE ts>?",
            (cutoff,)).fetchall()
        out: dict[str, dict[str, object]] = {}
        lat: dict[str, list[float]] = {}
        for provider,status,outcome,latency,tokens in rows:
            h=out.setdefault(str(provider),{"provider":str(provider),"calls":0,"success":0,"quality_fail":0,"errors":0,"tokens":0})
            h["calls"]=int(str(h["calls"]))+1; h["tokens"]=int(str(h["tokens"]))+int(tokens or 0)
            if status==200 and outcome in ("success","unused","unknown"): h["success"]=int(str(h["success"]))+1
            if outcome=="quality": h["quality_fail"]=int(str(h["quality_fail"]))+1
            if status!=200 or outcome=="error": h["errors"]=int(str(h["errors"]))+1
            if latency is not None: lat.setdefault(str(provider),[]).append(float(latency))
        for provider,vals in lat.items():
            vals.sort()
            out[provider]["latency_p50_ms"]=vals[int(round(.5*(len(vals)-1)))]
            out[provider]["latency_p95_ms"]=vals[int(round(.95*(len(vals)-1)))]
        return out

    def close(self) -> None:
        self.db.close()
