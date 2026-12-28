"""Test Fase 58 micro3 C1 — coerenza leggera in processo (stdlib, offline).

Copre i quattro punti richiesti: digest cambia (file/config/catalogo), epoch
monotono con bump, stale rilevato (proiezione vs sorgente), decision record
JSONL valido e sanitizzato (mai segreto/prompt). Nessuna rete, nessuna
dipendenza terza, nessuno stato del repo toccato (tutto in ``tmp_path``).
"""
from __future__ import annotations

import json
from pathlib import Path

from fangbridge.coherence import (
    Projection,
    Verdict,
    append_record,
    bump_epoch,
    catalog_digest,
    check_stale,
    config_digest,
    file_digest,
    read_epoch,
    read_projection,
    read_records,
    record_from_dict,
    record_to_dict,
    source_digest,
    write_epoch,
    write_projection,
)

_REQUIRED_FIELDS = {
    "ts", "capability", "verdict", "reason", "rule",
    "scope", "card_hash", "policy_hash",
}


def test_file_digest_changes(tmp_path: Path) -> None:
    f = tmp_path / "f.txt"
    f.write_text("alpha", encoding="utf-8")
    d1 = file_digest(f)
    f.write_text("beta", encoding="utf-8")
    d2 = file_digest(f)
    assert d1 != d2
    assert len(d1) == 64 and len(d2) == 64


def test_config_digest_changes_and_canonical() -> None:
    d1 = config_digest({"a": 1, "b": "x"})
    d2 = config_digest({"a": 2, "b": "x"})
    assert d1 != d2
    # ordine delle chiavi irrilevante (serializzazione canonica)
    assert config_digest({"a": 1, "b": "x"}) == config_digest({"b": "x", "a": 1})


def test_catalog_digest_changes() -> None:
    d1 = catalog_digest([{"id": "a"}, {"id": "b"}])
    d2 = catalog_digest([{"id": "a"}, {"id": "c"}])
    d3 = catalog_digest([{"id": "a"}, {"id": "b"}])
    assert d1 != d2
    assert d1 == d3


def test_epoch_monotonic_bump(tmp_path: Path) -> None:
    p = tmp_path / "state" / "epoch.json"
    assert read_epoch(p) == 0  # assente -> fail-closed
    e1 = bump_epoch(p)
    e2 = bump_epoch(p)
    e3 = bump_epoch(p)
    assert (e1, e2, e3) == (1, 2, 3)
    assert e1 < e2 < e3
    # write_epoch non diminuisce mai il valore persistito
    assert write_epoch(p, 1) == 3
    assert read_epoch(p) == 3
    # il file è JSON persistito fuori repo
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["epoch"] == 3


def test_stale_detected_and_clean(tmp_path: Path) -> None:
    state = tmp_path / "state"
    proj_path = state / "projection.json"
    catalog = tmp_path / "catalog.json"
    config = tmp_path / "config.toml"
    catalog.write_text('{"servers": {}}', encoding="utf-8")
    config.write_text("x = 1\n", encoding="utf-8")

    digest = source_digest(catalog, config)
    # nessuna proiezione -> stale (assente)
    res = check_stale(digest, read_projection(proj_path))
    assert res.stale is True
    assert res.reason == "proiezione assente"

    # proiezione coerente -> non stale
    write_projection(proj_path, Projection(digest=digest, epoch=7, kind="source", ts=1.0))
    res2 = check_stale(digest, read_projection(proj_path))
    assert res2.stale is False
    assert res2.reason == "coerente"

    # sorgente cambiata -> stale rilevato
    config.write_text("x = 2\n", encoding="utf-8")
    new_digest = source_digest(catalog, config)
    res3 = check_stale(new_digest, read_projection(proj_path))
    assert res3.stale is True
    assert res3.projected_digest == digest
    assert res3.source_digest == new_digest
    assert res3.epoch == 7


def test_decision_record_valid_schema(tmp_path: Path) -> None:
    ledger = tmp_path / "decisions.jsonl"
    rec = append_record(
        ledger,
        capability="core.shell",
        verdict=Verdict.BLOCK,
        reason="privilegiato, gate esplicito richiesto",
        rule="privileged: solo opt-in",
        scope="session",
        card_hash="A" * 64,
        policy_hash="B" * 64,
        outcome="denied",
    )
    assert rec.verdict is Verdict.BLOCK
    assert rec.card_hash == "a" * 64  # normalizzato lowercase
    assert record_from_dict(record_to_dict(rec)) == rec

    # schema unico: tutti e tre i verdetti convivono nello stesso ledger
    append_record(ledger, "web.search", Verdict.SELECTION, "ok", "public", "global",
                  "C" * 64, "D" * 64)
    append_record(ledger, "privilegiato.db", Verdict.EXCLUSION, "nicchia", "non-core", "project",
                  "E" * 64, "F" * 64)

    records = read_records(ledger)
    assert len(records) == 3
    assert {r.verdict for r in records} == {Verdict.SELECTION, Verdict.EXCLUSION, Verdict.BLOCK}

    # JSONL: una riga per record, schema unico con outcome opzionale
    lines = ledger.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 3
    for line in lines:
        obj = json.loads(line)
        assert set(obj) >= _REQUIRED_FIELDS
        assert obj["verdict"] in {"selection", "exclusion", "block"}
    assert "outcome" in json.loads(lines[0])
    assert "outcome" not in json.loads(lines[1])


def test_decision_record_sanitized(tmp_path: Path) -> None:
    ledger = tmp_path / "decisions.jsonl"
    api_key = "abcd1234"
    token = "xyzw9876"
    append_record(
        ledger,
        capability="core.secret",
        verdict=Verdict.BLOCK,
        reason=f"denied: api_key={api_key} non autorizzato",
        rule=f"rule: token={token} obbligatorio",
        scope="session",
        card_hash="1" * 64,
        policy_hash="2" * 64,
    )
    rec = read_records(ledger)[0]
    assert api_key not in rec.reason
    assert token not in rec.rule
    assert "api_key=" not in rec.reason
    # nessun segreto sopravvive nel file raw
    raw = ledger.read_text(encoding="utf-8")
    assert api_key not in raw
    assert token not in raw


def test_decision_record_ignores_malformed(tmp_path: Path) -> None:
    ledger = tmp_path / "decisions.jsonl"
    ledger.write_text('{"verdict": "selection"}\nnot-json\n', encoding="utf-8")
    assert read_records(ledger) == []
