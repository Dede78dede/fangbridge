"""Test offline del wiring manutenzione daily -> FreePool (Fase 52b).

Nessuna rete: config e ledger sintetici in tmp_path, trasporto mock, clock
e ``now`` iniettati per determinismo. Verifica: skip su flag off (senza
creare ledger), gate max 1/giorno, registrazione outcome (success -> unused,
nessuna riga ``unknown`` residua) e skip su nessun provider free eleggibile.
"""
from __future__ import annotations

import pathlib
import sqlite3
from datetime import datetime, timezone
from typing import Any

from fangbridge.free_pool import ProviderTimeout
from fangbridge.free_pool.maintenance import run_maintenance_pool

# Mezzogiorno UTC: dopo la mezzanotte locale in ogni fuso reale (-12..+14),
# così il gate 1/giorno è deterministico indipendentemente dalla TZ della macchina.
FIXED = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
EPOCH = FIXED.timestamp()


def make_config(tmp: pathlib.Path, enabled: bool) -> pathlib.Path:
    cfg = tmp / "free-pool.toml"
    cfg.write_text(
        f'[pool]\nenabled = {str(enabled).lower()}\nmaintenance_daily_only = true\n'
        'paid_fallback = false\ndefault_data_class = "public"\n\n'
        '[aliases.maintenance]\nproviders = ["fake"]\n\n'
        '[providers.fake]\nmodel = "fake-model"\n'
        'base_url = "https://example.invalid/v1"\nfree = true\n'
        'max_data_class = "public"\n'
        '[providers.fake.quota]\nverified_on = "2026-12-22"\n',
        encoding="utf-8",
    )
    return cfg


def ok_transport(*args: Any) -> tuple[int | None, dict[str, Any]]:
    return 200, {
        "choices": [{"message": {"content": "OK"}}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 1},
    }


def timeout_transport(*args: Any) -> tuple[int | None, dict[str, Any]]:
    raise ProviderTimeout("fake timeout")


def rows(db: pathlib.Path) -> list[sqlite3.Row]:
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    out = conn.execute("SELECT * FROM calls").fetchall()
    conn.close()
    return out


def test_disabled_skips_without_ledger(tmp_path: pathlib.Path) -> None:
    cfg = make_config(tmp_path, enabled=False)
    ledger = tmp_path / "ledger.sqlite3"
    res = run_maintenance_pool(config_path=cfg, ledger_path=ledger,
                               transport=ok_transport, clock=lambda: EPOCH, now=FIXED)
    assert res["status"] == "skipped"
    assert "enabled=false" in res["reason"]
    assert not ledger.exists()  # skip senza consumare pool né creare ledger


def test_gate_once_per_day(tmp_path: pathlib.Path) -> None:
    cfg = make_config(tmp_path, enabled=True)
    ledger = tmp_path / "ledger.sqlite3"
    first = run_maintenance_pool(config_path=cfg, ledger_path=ledger,
                                 transport=ok_transport, clock=lambda: EPOCH, now=FIXED)
    second = run_maintenance_pool(config_path=cfg, ledger_path=ledger,
                                  transport=ok_transport, clock=lambda: EPOCH, now=FIXED)
    assert first["status"] == "ok"
    assert second["status"] == "skipped"
    assert "max 1/giorno" in second["reason"]
    assert len(rows(ledger)) == 1  # nessuna seconda chiamata


def test_success_records_unused_outcome(tmp_path: pathlib.Path) -> None:
    cfg = make_config(tmp_path, enabled=True)
    ledger = tmp_path / "ledger.sqlite3"
    res = run_maintenance_pool(config_path=cfg, ledger_path=ledger,
                               transport=ok_transport, clock=lambda: EPOCH, now=FIXED)
    assert res["status"] == "ok"
    assert res["provider"] == "fake"
    assert res["model"] == "fake-model"
    assert res["outcome"] == "unused"
    got = rows(ledger)
    assert len(got) == 1
    assert got[0]["alias"] == "maintenance"
    assert got[0]["outcome"] == "unused"
    assert all(r["outcome"] != "unknown" for r in got)


def test_transport_failure_marks_unknown_as_error(tmp_path: pathlib.Path) -> None:
    cfg = make_config(tmp_path, enabled=True)
    ledger = tmp_path / "ledger.sqlite3"
    res = run_maintenance_pool(config_path=cfg, ledger_path=ledger,
                               transport=timeout_transport, clock=lambda: EPOCH, now=FIXED)
    assert res["status"] == "skipped"
    assert "nessun provider free eleggibile" in res["reason"]
    got = rows(ledger)
    assert len(got) == 2  # tentativo + retry
    assert all(r["outcome"] == "error" for r in got)  # unknown -> error (§ outcome 100%)
    assert all(r["error_kind"] == "timeout" for r in got)
