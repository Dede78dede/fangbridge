"""Fase259: miglioramenti nativi shadow deterministici locali.

Negativi obbligatori: segreti in ogni superficie, cicli causali, chain
rotta, failure-fix non verificato/stale, settlement con contenuto o
SECRET, prefisso volatile/non canonico, ladder con gap/stale/skipped,
sessioni scadute/SECRET/redazione, auto-apply/promote/default rifiutati.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path

import pytest

from fangbridge import native_shadow as ns

ROOT = Path(__file__).resolve().parents[1]
NOW = 1_800_000_000
FAKE = "sk-" + "x" * 24  # costruito: nessun letterale segreto nel repo
DAY = 86_400


def _edge(source: str = "a", target: str = "b", relation: str = "causes",
          **over: object) -> dict:
    base: dict = {
        "source_id": source, "target_id": target, "relation": relation,
        "evidence": {"kind": "test", "ref": "tests/test_x.py::test_y"},
        "data_class": "internal", "created_at_epoch": NOW - 60,
    }
    base.update(over)
    return base


def _fix(**over: object) -> dict:
    base: dict = {
        "failure_id": "ssh-proxy-3128",
        "signature": "ssh reset before banner proxy 3128",
        "symptom": "connessione ssh resettata prima del banner",
        "root_cause": "porta proxy egress invece del tunnel tailnet 3130",
        "fix_summary": "usare proxy 3130 con identita esplicita",
        "evidence": {"kind": "test", "result": "passed",
                     "test_ref": "tests/test_fase259_native_shadow.py",
                     "commit": "42989ea"},
        "verified_at_epoch": NOW - DAY, "verifier_id": "muse",
        "data_class": "internal", "tags": ["ssh", "proxy"],
        "status": "verified",
    }
    base.update(over)
    return base


def _session(**over: object) -> dict:
    base: dict = {
        "session_id": "sess-1", "title": "Memoria e provider free",
        "summary": "discussione memoria engram e crediti provider",
        "status": "closed", "data_class": "internal",
        "tags": ["memoria"], "updated_at_epoch": NOW - DAY,
    }
    base.update(over)
    return base


# ---------------------------------------------------------- causal ledger
def test_causal_append_chain_query_e_permessi(tmp_path: Path) -> None:
    ledger = tmp_path / "state" / "causal.jsonl"
    r1 = ns.append_causal_edge(ledger, _edge(), now_epoch=NOW)
    r2 = ns.append_causal_edge(
        ledger, _edge("b", "c", "enables"), now_epoch=NOW)
    assert r1["records"] == 1 and r2["records"] == 2
    assert r2["appended"]["prev_hash"] == r1["head_hash"]
    assert stat.S_IMODE(os.stat(ledger).st_mode) == 0o600
    records = ns.read_causal_ledger(ledger)
    verdict = ns.verify_causal_records(records)
    assert verdict["ok"] is True and verdict["records"] == 2
    q = ns.query_causal_edges(records, source_id="b")
    assert q["total"] == 1 and q["read_only"] is True


def test_causal_ciclo_duplicato_selfloop_segretie_auto(tmp_path: Path) -> None:
    ledger = tmp_path / "causal.jsonl"
    ns.append_causal_edge(ledger, _edge("a", "b"), now_epoch=NOW)
    ns.append_causal_edge(ledger, _edge("b", "c"), now_epoch=NOW)
    with pytest.raises(ns.NativeRefusedError):  # ciclo a->b->c->a
        ns.append_causal_edge(ledger, _edge("c", "a"), now_epoch=NOW)
    with pytest.raises(ns.NativeRefusedError):  # duplicato
        ns.append_causal_edge(ledger, _edge("a", "b"), now_epoch=NOW)
    with pytest.raises(ns.NativeRefusedError):  # self-loop
        ns.append_causal_edge(ledger, _edge("a", "a"), now_epoch=NOW)
    with pytest.raises(ns.NativeRefusedError):  # segreto nella nota
        ns.append_causal_edge(
            ledger, _edge("x", "y", note=f"chiave {FAKE}"), now_epoch=NOW)
    with pytest.raises(ns.NativeRefusedError):  # SECRET
        ns.append_causal_edge(
            ledger, _edge("x", "y", data_class="secret"), now_epoch=NOW)
    with pytest.raises(ns.NativeRefusedError):  # auto-apply
        ns.append_causal_edge(
            ledger, _edge("x", "y", auto_apply=True), now_epoch=NOW)
    with pytest.raises(ns.NativeRefusedError):  # evidenza assente
        bad = _edge("x", "y")
        del bad["evidence"]
        ns.append_causal_edge(ledger, bad, now_epoch=NOW)
    assert len(ns.read_causal_ledger(ledger)) == 2  # niente di parziale


def test_causal_chain_manomessa_rifiuta_append(tmp_path: Path) -> None:
    ledger = tmp_path / "causal.jsonl"
    ns.append_causal_edge(ledger, _edge(), now_epoch=NOW)
    lines = ledger.read_text(encoding="utf-8").splitlines()
    rec = json.loads(lines[0])
    rec["target_id"] = "tampered"
    ledger.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    verdict = ns.verify_causal_records(ns.read_causal_ledger(ledger))
    assert verdict["ok"] is False and verdict["findings"]
    with pytest.raises(ns.NativeRefusedError):
        ns.append_causal_edge(ledger, _edge("b", "c"), now_epoch=NOW)


# ------------------------------------------------------------- failure-fix
def test_failure_fix_solo_verificato_fts5_e_stale(tmp_path: Path) -> None:
    db = tmp_path / "ff.sqlite3"
    added = ns.add_failure_fix(db, _fix(), now_epoch=NOW)
    assert added["duplicate"] is False
    assert ns.add_failure_fix(db, _fix(), now_epoch=NOW)["duplicate"] is True
    with pytest.raises(ns.NativeRefusedError):  # stesso id, altro contenuto
        ns.add_failure_fix(db, _fix(fix_summary="altro"), now_epoch=NOW)
    out = ns.search_failure_fix(db, "ssh proxy banner", now_epoch=NOW)
    assert [r["failure_id"] for r in out["results"]] == ["ssh-proxy-3128"]
    assert out["results"][0]["auto_apply"] is False
    assert out["results"][0]["suggestion_only"] is True
    # stale: escluso di default, visibile solo dichiarato e marcato
    stale = _fix(failure_id="vecchio", verified_at_epoch=NOW - 400 * DAY)
    ns.add_failure_fix(db, stale, now_epoch=NOW)
    out = ns.search_failure_fix(db, "ssh proxy", now_epoch=NOW)
    assert out["stale_excluded"] == 1
    assert all(not r["stale"] for r in out["results"])
    out = ns.search_failure_fix(db, "ssh proxy", now_epoch=NOW,
                                include_stale=True)
    assert any(r["stale"] for r in out["results"])


def test_failure_fix_non_verificato_e_segreti_rifiutati(tmp_path: Path) -> None:
    db = tmp_path / "ff.sqlite3"
    for bad in (
            _fix(status="proposed"),
            _fix(evidence={"kind": "test", "result": "failed",
                           "test_ref": "tests/test_x.py",
                           "commit": "42989ea"}),
            _fix(evidence={"kind": "test", "result": "skipped",
                           "test_ref": "tests/test_x.py",
                           "commit": "42989ea"}),
            _fix(evidence={"kind": "test", "result": "passed",
                           "test_ref": "tests/test_x.py"}),
            _fix(symptom=f"errore con {FAKE}"),
            _fix(data_class="secret"),
            _fix(auto_apply=True),
            _fix(verified_at_epoch=NOW + 10 * DAY),
    ):
        with pytest.raises(ns.NativeRefusedError):
            ns.add_failure_fix(db, bad, now_epoch=NOW)
    out = ns.search_failure_fix(db, "ssh", now_epoch=NOW)
    assert out["results"] == []  # nessun rifiutato e' entrato


# ------------------------------------------------------ context settlement
def test_settlement_receipt_senza_contenuto_e_verify() -> None:
    items = [
        {"id": "instr", "kind": "instruction", "data_class": "internal",
         "content": "regole locali riservate di progetto",
         "source_ref": "instructions.md"},
        {"id": "schema", "kind": "tool-schema", "data_class": "public",
         "sha256": hashlib.sha256(b"{}").hexdigest(), "bytes": 2,
         "source_ref": "schema.json"},
    ]
    receipt = ns.context_settlement(items, now_epoch=NOW)
    assert receipt["verdict"] == "settled"
    assert receipt["contains_content"] is False
    assert "riservate" not in json.dumps(receipt)
    assert receipt["total_bytes"] == len(items[0]["content"].encode()) + 2
    # deterministico a parita' di contenuto (timestamp fuori dal receipt_id)
    again = ns.context_settlement(items, now_epoch=NOW + 3600)
    assert again["receipt_id"] == receipt["receipt_id"]
    ok = ns.verify_settlement(receipt, items, now_epoch=NOW)
    assert ok["ok"] is True
    changed = [dict(items[0], content="regole cambiate"), items[1]]
    bad = ns.verify_settlement(receipt, changed, now_epoch=NOW)
    assert bad["ok"] is False and bad["mismatched_ids"] == ["instr"]


def test_settlement_stale_budget_secret_e_auto() -> None:
    stale = ns.context_settlement(
        [{"id": "old", "kind": "memory", "data_class": "internal",
          "content": "nota", "expires_at_epoch": NOW - 1}],
        now_epoch=NOW)
    assert stale["verdict"] == "stale" and stale["stale_ids"] == ["old"]
    over = ns.context_settlement(
        [{"id": "big", "kind": "doc", "data_class": "public",
          "content": "x" * 4000}], now_epoch=NOW, max_est_tokens=10)
    assert over["verdict"] == "over-budget" and over["auto_truncate"] is False
    with pytest.raises(ns.NativeRefusedError):  # SECRET mai, nemmeno hash
        ns.context_settlement(
            [{"id": "s", "kind": "doc", "data_class": "secret",
              "content": "x"}], now_epoch=NOW)
    with pytest.raises(ns.NativeRefusedError):  # segreto-like nel contenuto
        ns.context_settlement(
            [{"id": "s", "kind": "doc", "data_class": "internal",
              "content": f"token {FAKE}"}], now_epoch=NOW)
    with pytest.raises(ns.NativeRefusedError):  # auto-apply
        ns.context_settlement(
            [{"id": "s", "kind": "doc", "data_class": "public",
              "content": "x", "auto_apply": True}], now_epoch=NOW)


# ------------------------------------------------ prefix audit + ladder
def test_prefix_audit_stabile_volatile_ordering() -> None:
    stable = ns.prefix_audit([
        {"id": "sys", "kind": "system", "data_class": "internal",
         "text": "Regole stabili.\n"},
        {"id": "dyn", "kind": "dynamic", "data_class": "internal",
         "text": "turno corrente"},
    ])
    assert stable["verdict"] == "byte-stable"
    assert stable["stable_prefix_bytes"] == len("Regole stabili.\n")
    assert "Regole" not in json.dumps(stable)
    volatile = ns.prefix_audit([
        {"id": "sys", "kind": "system", "data_class": "internal",
         "text": "Oggi 2026-12-29 session_id=abc123\r\n"},
        {"id": "dyn", "kind": "dynamic", "data_class": "internal",
         "text": "x"},
        {"id": "late", "kind": "skills", "data_class": "internal",
         "text": "skill dopo dynamic\n"},
    ])
    kinds = {f["kind"] for f in volatile["findings"]}
    assert "volatile:iso-date" in kinds
    assert "volatile:session-id" in kinds
    assert "non-canonical-bytes" in kinds
    assert "stable-after-dynamic" in kinds
    with pytest.raises(ns.NativeRefusedError):
        ns.prefix_audit([{"id": "s", "kind": "system",
                          "data_class": "secret", "text": "x"}])
    with pytest.raises(ns.NativeRefusedError):
        ns.prefix_audit([{"id": "s", "kind": "system",
                          "data_class": "internal", "text": FAKE}])


def test_prefix_compare_primo_byte_e_riuso() -> None:
    before = [{"id": "sys", "kind": "system", "data_class": "internal",
               "text": "abcdefghij"}]
    after = [{"id": "sys", "kind": "system", "data_class": "internal",
              "text": "abcdeXYZij"}]
    cmp_ = ns.prefix_compare(before, after)
    assert cmp_["common_prefix_bytes"] == 5
    assert cmp_["first_diff_byte"] == 5
    assert cmp_["first_diff_segment_id"] == "sys"
    assert cmp_["cache_reuse_ratio_est"] == 0.5
    same = ns.prefix_compare(before, before)
    assert same["identical"] is True and same["verdict"] == "stable"


def test_verifier_ladder_contigua_stale_gap_auto() -> None:
    def ev(level: str, result: str = "passed", age_days: int = 0) -> dict:
        return {"level": level, "result": result, "ref": f"ev-{level}",
                "at_epoch": NOW - age_days * DAY}
    ladder = ns.verifier_ladder(
        [ev("L0"), ev("L1"), ev("L2"), ev("L3", "skipped")],
        now_epoch=NOW)
    assert ladder["highest_contiguous_passed"] == "L2"
    assert ladder["blocked_at"] == "L3" and ladder["next_level"] == "L3"
    assert ladder["promotion_allowed"] is False
    gap = ns.verifier_ladder([ev("L0"), ev("L2")], now_epoch=NOW)
    assert gap["highest_contiguous_passed"] == "L0"
    stale = ns.verifier_ladder([ev("L0", age_days=90)], now_epoch=NOW)
    assert stale["highest_contiguous_passed"] is None
    failed = ns.verifier_ladder(
        [ev("L0"), ev("L1", "failed")], now_epoch=NOW)
    assert failed["blocked_at"] == "L1"
    with pytest.raises(ns.NativeRefusedError):
        ns.verifier_ladder([dict(ev("L0"), auto_promote=True)],
                           now_epoch=NOW)


# ------------------------------------------------ dynamic need search
def test_need_search_filtri_scadenza_redazione() -> None:
    records = [
        _session(),
        _session(session_id="sess-old", updated_at_epoch=NOW - 200 * DAY),
        _session(session_id="sess-secret", data_class="secret",
                 summary="memoria segreta"),
        _session(session_id="sess-leak",
                 summary=f"memoria con chiave {FAKE} e a@b.example"),
        _session(session_id="sess-other", title="Cucina",
                 summary="ricette pasta", tags=["cucina"]),
    ]
    out = ns.search_sessions(records, "memoria provider", now_epoch=NOW)
    ids = [r["session_id"] for r in out["results"]]
    assert "sess-1" in ids and "sess-leak" in ids
    assert "sess-old" not in ids and out["expired_excluded"] == 1
    assert "sess-secret" not in ids and out["secret_excluded"] == 1
    dumped = json.dumps(out)
    assert FAKE not in dumped and "a@b.example" not in dumped
    assert "[REDACTED]" in dumped
    assert out["read_only"] is True
    assert all(r["auto_open"] is False for r in out["results"])
    # filtri
    tagged = ns.search_sessions(records, "memoria", now_epoch=NOW,
                                tags=["memoria"])
    assert {r["session_id"] for r in tagged["results"]} <= {
        "sess-1", "sess-leak"}
    expired = ns.search_sessions(records, "memoria", now_epoch=NOW,
                                 include_expired=True)
    assert any(r["expired"] for r in expired["results"])
    with pytest.raises(ns.NativeRefusedError):  # SECRET come filtro
        ns.search_sessions(records, "memoria", now_epoch=NOW,
                           data_class="secret")
    with pytest.raises(ns.NativeRefusedError):  # intervallo invertito
        ns.search_sessions(records, "memoria", now_epoch=NOW,
                           since_epoch=NOW, until_epoch=NOW - DAY)


def test_need_search_file_read_only_e_nome_segreto(tmp_path: Path) -> None:
    path = tmp_path / "sessions.jsonl"
    path.write_text(json.dumps(_session()) + "\n", encoding="utf-8")
    before = path.read_bytes()
    out = ns.search_sessions_file(path, "memoria", now_epoch=NOW)
    assert out["source_unchanged"] is True and out["results"]
    assert path.read_bytes() == before
    secret_named = tmp_path / "secrets.jsonl"
    secret_named.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ns.NativeRefusedError):
        ns.search_sessions_file(secret_named, "memoria", now_epoch=NOW)


# ------------------------------------------------------------- CLI/catalogo
def test_cli_status_apply_promote_rifiutati(
        capsys: pytest.CaptureFixture[str]) -> None:
    assert ns.main(["status"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["result"]["state"] == "shadow"
    assert out["result"]["gate_tomorrow_not_implemented"] == [
        "cache-maximal", "kvhawk-superfact-ast"]
    for cmd in ("apply", "promote"):
        assert ns.main([cmd]) == 2
        assert "vietato" in capsys.readouterr().out


def test_catalogo_componenti_config_doc_coerenti() -> None:
    catalog = json.loads(
        (ROOT / "config/tool-catalog.json").read_text(encoding="utf-8"))
    components = json.loads(
        (ROOT / "config/component-state.json").read_text(encoding="utf-8"))
    assert len(catalog["entries"]) == 128
    assert len(components["components"]) == 109
    for entry_id in ("causal-edges-ledger", "failure-fix-fts5",
                     "context-settlement", "prefix-audit-ladder",
                     "dynamic-need-search"):
        entry = [e for e in catalog["entries"] if e["id"] == entry_id]
        assert len(entry) == 1 and entry[0]["state"] == "shadow"
        assert entry[0]["data_classes"] == ["public", "internal"]
        assert entry[0]["doc"] == "docs/259-native-shadow-patterns.md"
        comp = [c for c in components["components"] if c["id"] == entry_id]
        assert comp and comp[0]["state"] == "shadow"
    cfg = json.loads(
        (ROOT / "config/native-shadow.json").read_text(encoding="utf-8"))
    assert cfg["state"] == "shadow" and cfg["auto_apply"] is False
    assert cfg["gate_tomorrow_not_implemented"] == [
        "cache-maximal", "kvhawk-superfact-ast"]
    assert (ROOT / "docs/259-native-shadow-patterns.md").exists()
    assert (ROOT / "scripts/fang-native-shadow").exists()
