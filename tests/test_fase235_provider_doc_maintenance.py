"""Fase235: manutenzione documento provider, hermetico tmp."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from fangbridge.provider_doc_maintenance import BEGIN, END, check

ROOT = Path(__file__).resolve().parents[1]


def _fixture(tmp_path: Path) -> dict:
    (tmp_path / "config").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "config/free-pool.toml").write_text(
        '[providers.demo]\nmodel="m"\n[providers.demo.quota]\n'
        'verified_on="2026-12-28"\n', encoding="utf-8")
    (tmp_path / "config/capability-passports.json").write_text(json.dumps({
        "passports": [{"id": "demo-provider", "epistemic": {
            "probe_date": "2026-12-28", "ttl_days": 7}}]}), encoding="utf-8")
    (tmp_path / "docs/REGISTRO-SCARTI.md").write_text("# scarti\n", encoding="utf-8")
    (tmp_path / "docs/234-provider-free-token-tabella-completa.md").write_text(
        f"# Provider\n\n{BEGIN}\nvecchio\n{END}\n", encoding="utf-8")
    (tmp_path / "config/provider-doc-maintenance.toml").write_text(
        'document="docs/234-provider-free-token-tabella-completa.md"\n'
        'sources=["config/free-pool.toml","config/capability-passports.json",'
        '"docs/REGISTRO-SCARTI.md"]\n'
        '[[deadlines]]\nid="pack"\nprovider="demo"\nlabel="Pack demo"\n'
        'date="2027-01-25"\nalert_days=[30,14,7,1]\naction="usa PUBLIC"\n'
        '[[key_checks]]\nprovider="Munito"\nenv="MUNITO_API_KEY"\n'
        'alert_if_missing=true\naction="registrazione operator"\n'
        '[[unknowns]]\nid="saldo"\nlabel="Saldo UNKNOWN"\naction="console operator"\n',
        encoding="utf-8")
    secrets = tmp_path / "secrets.env"
    secrets.write_text("BASETEN_API_KEY=valore-mai-in-output\n", encoding="utf-8")
    return {"root": tmp_path, "state_path": tmp_path / "state.json",
            "secrets_path": secrets,
            "onboarding_state": tmp_path / "onboarding.json"}


def test_check_deadline_key_unknown_no_secret_value(tmp_path):
    kw = _fixture(tmp_path)
    result = check(now=date(2026, 12, 28), apply=True, **kw)
    assert result["deadlines"][0]["days_remaining"] == 28
    assert result["deadlines"][0]["bucket"] == "<=30d"
    assert result["keys"] == {"MUNITO_API_KEY": "missing"}
    ids = {a["id"] for a in result["alerts_active"]}
    assert "deadline-soon:pack:<=30d" in ids
    assert "key-missing:MUNITO_API_KEY" in ids
    assert "unknown:saldo" in ids
    assert "regolo-trial-not-started" in ids
    assert result["doc_updated"] is True
    blob = json.dumps(result) + Path(kw["state_path"]).read_text()
    blob += (tmp_path / "docs/234-provider-free-token-tabella-completa.md").read_text()
    assert "valore-mai-in-output" not in blob
    # Secondo check stesso giorno: blocco materiale invariato, alert dedup.
    again = check(now=date(2026, 12, 28), apply=True, **kw)
    assert again["doc_updated"] is False
    assert again["alerts_new"] == []
    assert again["alerts_repeated"]


def test_source_change_and_expired_passport_alert(tmp_path):
    kw = _fixture(tmp_path)
    check(now=date(2026, 12, 28), apply=True, **kw)
    (tmp_path / "docs/REGISTRO-SCARTI.md").write_text("# scarti\nnuovo\n",
                                                      encoding="utf-8")
    result = check(now=date(2027, 1, 10), apply=True, **kw)
    assert result["changed_sources"] == ["docs/REGISTRO-SCARTI.md"]
    assert result["passport_stale"] == ["demo-provider"]
    ids = {a["id"] for a in result["alerts_new"]}
    assert "doc-sources-changed" in ids
    assert "passport-stale" in ids
    assert result["doc_updated"] is True


def test_real_config_and_maintenance_wiring():
    cfg = (ROOT / "config/provider-doc-maintenance.toml").read_text(encoding="utf-8")
    assert "2027-01-25" in cfg and "MUNITO_API_KEY" in cfg
    assert "REGOLO_API_KEY" in cfg and "BASETEN_API_KEY" in cfg
    maintenance = (ROOT / "scripts/fang-manutenzione-daily").read_text(encoding="utf-8")
    assert "provider_doc_maintenance" in maintenance
    assert "provider-doc-fase235" in maintenance
    doc = (ROOT / "docs/234-provider-free-token-tabella-completa.md").read_text(
        encoding="utf-8")
    assert BEGIN in doc and END in doc
    assert "Fase235" in doc
