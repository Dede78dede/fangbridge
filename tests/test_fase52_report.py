"""Test offline del report osservazione Fase 52 (scripts/fang-fase52-report).

Nessuna rete: ledger e config sintetici in tmp_path, ``--now`` iniettato per
determinismo. Verifica anche che il runner non modifichi il ledger (sola
lettura) e che il JSON di uscita sia coerente con le soglie doc85 §3.
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "fang-fase52-report"
T0 = datetime(2026, 12, 23, 3, 30, tzinfo=timezone.utc)  # 04:30 CET

SCHEMA = """
CREATE TABLE calls (
    id INTEGER PRIMARY KEY, ts TEXT NOT NULL, provider TEXT NOT NULL,
    model TEXT NOT NULL, alias TEXT NOT NULL,
    data_class TEXT NOT NULL CHECK (data_class IN ('public','internal')),
    tokens_in INTEGER, tokens_out INTEGER, neurons REAL, status INTEGER,
    latency_ms INTEGER, outcome TEXT NOT NULL DEFAULT 'unknown',
    error_kind TEXT);
"""


def make_config(tmp: pathlib.Path) -> pathlib.Path:
    cfg = tmp / "free-pool.toml"
    cfg.write_text(
        '[pool]\nenabled = false\nmaintenance_daily_only = true\n'
        'paid_fallback = false\ndefault_data_class = "public"\n\n'
        '[aliases.maintenance]\nproviders = ["groq", "cloudflare"]\n\n'
        '[providers.groq]\nmodel = "openai/gpt-oss-20b"\n'
        'base_url = "https://api.groq.com/openai/v1"\n'
        'api_key_env = "GROQ_API_KEY"\nfree = true\nmax_data_class = "public"\n'
        '[providers.groq.quota]\nrpm = 10\nrpd = 100\ntpm = 8000\ntpd = 200000\n'
        'verified_on = "2026-12-22"\n\n'
        '[providers.cloudflare]\n'
        'model = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"\n'
        'base_url = "https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/v1"\n'
        'api_key_env = "CLOUDFLARE_API_TOKEN"\nfree = true\nmax_data_class = "public"\n'
        '[providers.cloudflare.quota]\nrpm = 60\nrpd = 500\ntpd = 1000000\n'
        'neurons_daily = 10000\nverified_on = "2026-12-22"\n',
        encoding="utf-8")
    return cfg


def make_ledger(tmp: pathlib.Path) -> pathlib.Path:
    db = tmp / "ledger.sqlite3"
    conn = sqlite3.connect(db)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
    return db


def add_row(db: pathlib.Path, ts: datetime, provider: str, alias: str = "maintenance",
            status: int = 200, outcome: str = "success", tokens_in: int = 10,
            tokens_out: int = 5, neurons: float = 0.0, error_kind: str | None = None,
            data_class: str = "public") -> None:
    conn = sqlite3.connect(db)
    conn.execute(
        "INSERT INTO calls(ts,provider,model,alias,data_class,tokens_in,"
        "tokens_out,neurons,status,latency_ms,outcome,error_kind) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (ts.isoformat(), provider, "m", alias, data_class, tokens_in, tokens_out,
         neurons, status, 100, outcome, error_kind))
    conn.commit()
    conn.close()


def run_report(db: pathlib.Path, cfg: pathlib.Path, now: datetime,
               t0: datetime = T0) -> dict:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--t0", t0.isoformat(),
         "--ledger", str(db), "--config", str(cfg),
         "--now", now.isoformat()],
        capture_output=True, text=True)
    assert proc.returncode == 0, f"rc={proc.returncode} stderr={proc.stderr}"
    return json.loads(proc.stdout)


def window(report: dict, label: str) -> dict:
    return next(w for w in report["windows"] if w["window"] == label)


def test_smoke_t0_plus_1_pass(tmp_path: pathlib.Path) -> None:
    db = make_ledger(tmp_path)
    cfg = make_config(tmp_path)
    now = T0 + timedelta(hours=26)
    add_row(db, T0 + timedelta(minutes=30), "groq", tokens_in=10, tokens_out=5)
    before = db.stat().st_size
    rep = run_report(db, cfg, now)
    assert rep["overall"] == "PASS"
    w = window(rep, "T0+1")
    assert w["status"] == "PASS"
    assert w["calls"] == 1
    by_check = {c["check"]: c for c in w["checks"]}
    assert by_check["success_baseline"]["rate"] == 1.0
    assert by_check["groq_quota_50"]["status"] == "PASS"
    assert by_check["cloudflare_neurons_50"]["status"] == "PASS"
    # Sola lettura: il ledger non viene toccato.
    assert db.stat().st_size == before


def test_hard_violations_fail(tmp_path: pathlib.Path) -> None:
    db = make_ledger(tmp_path)
    cfg = make_config(tmp_path)
    now = T0 + timedelta(hours=26)
    add_row(db, T0 + timedelta(minutes=30), "groq")  # ok
    add_row(db, T0 + timedelta(minutes=31), "groq", status=402,
            outcome="error", error_kind="payment_required")
    add_row(db, T0 + timedelta(minutes=32), "groq", status=200,
            outcome="unknown", error_kind="secret_blocked")
    add_row(db, T0 + timedelta(minutes=33), "cloudflare", status=429,
            outcome="error")
    add_row(db, T0 + timedelta(minutes=34), "cloudflare", status=200,
            outcome="success")  # retry entro cooldown 900s -> in loop
    rep = run_report(db, cfg, now)
    assert rep["overall"] == "FAIL"
    w = window(rep, "T0+1")
    by_check = {c["check"]: c for c in w["checks"]}
    assert by_check["zero_paid"]["status"] == "FAIL"
    assert by_check["zero_segreti"]["status"] == "FAIL"
    assert by_check["outcome_100"]["status"] == "FAIL"
    assert by_check["breaker_429"]["retry_in_loop"] == 1
    assert by_check["breaker_429"]["status"] == "FAIL"


def test_empty_ledger_insufficient(tmp_path: pathlib.Path) -> None:
    db = make_ledger(tmp_path)
    cfg = make_config(tmp_path)
    rep = run_report(db, cfg, T0 + timedelta(hours=26))
    assert rep["overall"] == "INSUFFICIENT"
    assert window(rep, "T0+1")["status"] == "INSUFFICIENT"


def test_quota_breach_fail(tmp_path: pathlib.Path) -> None:
    db = make_ledger(tmp_path)
    cfg = make_config(tmp_path)
    now = T0 + timedelta(hours=26)
    # 60% della quota token giornaliera Groq in un solo giorno (tpd 200000).
    add_row(db, T0 + timedelta(minutes=30), "groq", tokens_in=70000, tokens_out=50000)
    # 60% dei Neurons giornalieri Cloudflare (10000).
    add_row(db, T0 + timedelta(minutes=31), "cloudflare", neurons=6000.0)
    rep = run_report(db, cfg, now)
    w = window(rep, "T0+1")
    by_check = {c["check"]: c for c in w["checks"]}
    assert by_check["groq_quota_50"]["status"] == "FAIL"
    assert by_check["cloudflare_neurons_50"]["status"] == "FAIL"


def test_closed_24h_excludes_current_day(tmp_path: pathlib.Path) -> None:
    db = make_ledger(tmp_path)
    cfg = make_config(tmp_path)
    now = T0 + timedelta(hours=26)  # closed = T0+2h
    # Riga dentro la finestra ma NON ancora chiusa (ts > closed).
    add_row(db, T0 + timedelta(hours=5), "groq")
    rep = run_report(db, cfg, now)
    assert window(rep, "T0+1")["calls"] == 0
    assert rep["overall"] == "INSUFFICIENT"


def test_missing_t0_fails_closed(tmp_path: pathlib.Path) -> None:
    db = make_ledger(tmp_path)
    cfg = make_config(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--ledger", str(db), "--config", str(cfg)],
        capture_output=True, text=True)
    assert proc.returncode == 2  # fail-closed: T0 obbligatorio
