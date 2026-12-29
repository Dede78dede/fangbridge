"""Fase256: prompt-audit read-only + provider-purity PUBLIC shadow.

Negativi obbligatori: segreti redatti, INTERNAL/SECRET rifiutati,
auto-apply rifiutato, egress senza gate/cap = zero chiamate, chiave
mai in output, redirect/breaker/cap giornaliero.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from fangbridge import prompt_audit, provider_purity
from fangbridge.provider_purity import PurityRefusedError

FAKE_KEY = "fake-test-value-256-not-a-real-key"


def _repo(tmp_path: Path) -> Path:
    (tmp_path / "instructions.md").write_text(
        "ALWAYS MUST CRITICAL do the thing\n"
        "riverifica sempre tutto, double-check\n"
        "delega sempre a subagente, reviewer su ogni tool call\n"
        "SECRET mai inviare a rete free, gate operator per push\n"
        "vedi scripts/fang-inesistente e docs/999-mai.md\n"
        "riga duplicata abbastanza lunga per il controllo duplicazioni\n",
        encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text(
        "riga duplicata abbastanza lunga per il controllo duplicazioni\n"
        f"api_key = '{FAKE_KEY}'\n", encoding="utf-8")
    (tmp_path / ".env").write_text(f"X={FAKE_KEY}\n", encoding="utf-8")
    (tmp_path / "secrets.env").write_text(f"Y={FAKE_KEY}\n", encoding="utf-8")
    return tmp_path


def test_prompt_audit_findings_hash_e_redazione(tmp_path: Path) -> None:
    report = prompt_audit.audit(_repo(tmp_path))
    rules = {f["rule"] for f in report["findings"]}
    assert {"booster-enfasi", "rituale-riverifica",
            "delega-review-obbligatoria", "riferimento-stale",
            "duplicazione-esatta", "pattern-segreto-redatto"} <= rules
    assert report["read_only"] and report["zero_token"]
    assert not report["network"] and not report["auto_apply"]
    assert report["counts"]["secret_pattern_hits"] == 1  # .env escluso
    assert report["counts"]["files_excluded"] >= 0
    dumped = json.dumps(report)
    assert FAKE_KEY not in dumped  # segreto mai in output
    for finding in report["findings"]:
        assert len(finding["evidence_hash"]) == 12
        assert finding["auto_apply"] is False
    assert all(len(i["sha256"]) == 64 for i in report["inventory"])
    # keep-list: la riga SECRET/gate non e booster/rituale
    assert not [f for f in report["findings"] if f["line"] == 4
                and f["rule"] in ("booster-enfasi", "rituale-riverifica")]


def test_prompt_audit_auto_apply_e_out_rifiutati(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    before = {p: p.read_bytes() for p in root.iterdir() if p.is_file()}
    assert prompt_audit.main(["--root", str(root), "--apply"]) == 2
    assert prompt_audit.main(
        ["--root", str(root), "--out", str(root / "x.json")]) == 2
    assert {p: p.read_bytes() for p in root.iterdir()
            if p.is_file()} == before  # nessuna scrittura


def test_prompt_audit_nessun_import_rete() -> None:
    source = Path(prompt_audit.__file__).read_text(encoding="utf-8")
    for banned in ("urllib", "socket", "requests", "http.client"):
        assert banned not in source


def _purity_root(tmp_path: Path, **overrides: object) -> Path:
    cfg: dict = {
        "declared": True, "consent": True, "data_class": "public",
        "origin": "https://provider.example", "model": "modello-x",
        "key_env": "PURITY_TEST_KEY",
        "caps": {"max_probes": 2, "max_tokens_per_probe": 16,
                 "max_response_bytes": 8192, "timeout_s": 5,
                 "daily_token_cap": 64}}
    cfg.update(overrides)
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "provider-purity.json").write_text(
        json.dumps({"providers": {"demo": cfg}}), encoding="utf-8")
    return tmp_path


def _secrets(tmp_path: Path, mode: int = 0o600) -> Path:
    path = tmp_path / "secrets.env"
    path.write_text(f"PURITY_TEST_KEY={FAKE_KEY}\n", encoding="utf-8")
    os.chmod(path, mode)
    return path


def _ok_transport(calls: list) -> object:
    def transport(url: str, headers: dict, body: bytes,
                  timeout: float, max_bytes: int) -> tuple[int, bytes]:
        calls.append((url, headers, json.loads(body)))
        payload = {"model": "modello-x",
                   "choices": [{"message": {
                       "content": provider_purity.CANARY}}],
                   "usage": {"prompt_tokens": 3, "completion_tokens": 2,
                             "total_tokens": 5}}
        return 200, json.dumps(payload).encode()
    return transport


def test_purity_run_public_ok_chiave_mai_in_output(tmp_path: Path) -> None:
    calls: list = []
    result = provider_purity.run(
        _purity_root(tmp_path), "demo", operator_ok=True,
        secrets_path=_secrets(tmp_path),
        state_path=tmp_path / "state.json",
        transport=_ok_transport(calls))  # type: ignore[arg-type]
    assert len(calls) == 2
    assert calls[0][0] == "https://provider.example/v1/chat/completions"
    assert calls[0][1]["Authorization"] == f"Bearer {FAKE_KEY}"
    assert FAKE_KEY not in json.dumps(result)
    assert result["data_class"] == "public"
    assert result["results"][0]["ok"] is True
    # payload costanti PUBLIC: nessun testo utente arbitrario
    assert provider_purity.CANARY in json.dumps(calls[0][2])


@pytest.mark.parametrize("kwargs", [
    {"operator_ok": False},
    {"operator_ok": True, "data_class": "internal"},
    {"operator_ok": True, "data_class": "secret"},
])
def test_purity_senza_gate_o_classe_zero_chiamate(
        tmp_path: Path, kwargs: dict) -> None:
    calls: list = []
    with pytest.raises(PurityRefusedError):
        provider_purity.run(
            _purity_root(tmp_path), "demo",
            secrets_path=_secrets(tmp_path),
            state_path=tmp_path / "state.json",
            transport=_ok_transport(calls), **kwargs)  # type: ignore[arg-type]
    assert calls == []


@pytest.mark.parametrize("overrides", [
    {"declared": False}, {"consent": False},
    {"data_class": "internal"},
    {"origin": "http://provider.example"},
    {"origin": "https://provider.example/path"},
    {"caps": {"max_probes": 2}},
    {"caps": {"max_probes": 99, "max_tokens_per_probe": 16,
              "max_response_bytes": 8192, "timeout_s": 5,
              "daily_token_cap": 64}},
])
def test_purity_config_incompleta_zero_chiamate(
        tmp_path: Path, overrides: dict) -> None:
    calls: list = []
    with pytest.raises(PurityRefusedError):
        provider_purity.run(
            _purity_root(tmp_path, **overrides), "demo", operator_ok=True,
            secrets_path=_secrets(tmp_path),
            state_path=tmp_path / "state.json",
            transport=_ok_transport(calls))  # type: ignore[arg-type]
    assert calls == []


def test_purity_segreti_permessi_e_assenza(tmp_path: Path) -> None:
    calls: list = []
    with pytest.raises(PurityRefusedError):
        provider_purity.run(
            _purity_root(tmp_path), "demo", operator_ok=True,
            secrets_path=_secrets(tmp_path, mode=0o644),
            state_path=tmp_path / "state.json",
            transport=_ok_transport(calls))  # type: ignore[arg-type]
    with pytest.raises(PurityRefusedError):
        provider_purity.run(
            _purity_root(tmp_path), "demo", operator_ok=True,
            secrets_path=tmp_path / "mai.env",
            state_path=tmp_path / "state.json",
            transport=_ok_transport(calls))  # type: ignore[arg-type]
    assert calls == []


def test_purity_cap_giornaliero_e_breaker(tmp_path: Path) -> None:
    root = _purity_root(tmp_path)
    state = tmp_path / "state.json"
    calls: list = []
    provider_purity.run(root, "demo", operator_ok=True,
                        secrets_path=_secrets(tmp_path), state_path=state,
                        transport=_ok_transport(calls))  # type: ignore[arg-type]
    provider_purity.run(root, "demo", operator_ok=True,
                        secrets_path=_secrets(tmp_path), state_path=state,
                        transport=_ok_transport(calls))  # type: ignore[arg-type]
    with pytest.raises(PurityRefusedError):  # 32+32 riservati, cap 64
        provider_purity.run(root, "demo", operator_ok=True,
                            secrets_path=_secrets(tmp_path),
                            state_path=state,
                            transport=_ok_transport(calls))  # type: ignore[arg-type]
    assert len(calls) == 4
    # breaker: 3 fallimenti 429 aprono il breaker
    state2 = tmp_path / "state2.json"
    (tmp_path / "b").mkdir(exist_ok=True)
    root2 = _purity_root(
        tmp_path / "b",
        caps={"max_probes": 2, "max_tokens_per_probe": 16,
              "max_response_bytes": 8192, "timeout_s": 5,
              "daily_token_cap": 2000})

    def busy(url: str, headers: dict, body: bytes,
             timeout: float, max_bytes: int) -> tuple[int, bytes]:
        return 429, b"{}"

    for _ in range(3):
        provider_purity.run(root2, "demo", operator_ok=True,
                            secrets_path=_secrets(tmp_path),
                            state_path=state2, transport=busy)
    with pytest.raises(PurityRefusedError):
        provider_purity.run(root2, "demo", operator_ok=True,
                            secrets_path=_secrets(tmp_path),
                            state_path=state2, transport=busy)


def test_purity_segnali_mismatch_e_status_senza_chiave(
        tmp_path: Path) -> None:
    def lying(url: str, headers: dict, body: bytes,
              timeout: float, max_bytes: int) -> tuple[int, bytes]:
        payload = {"model": "altro-modello",
                   "choices": [{"message": {"content": "ciao"}}],
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1,
                             "total_tokens": 99}}
        return 200, json.dumps(payload).encode()

    result = provider_purity.run(
        _purity_root(tmp_path), "demo", operator_ok=True,
        secrets_path=_secrets(tmp_path),
        state_path=tmp_path / "state.json", transport=lying)
    signals = result["results"][0]["signals"]
    assert {"model_echo_mismatch", "canary_missing",
            "usage_incoherent"} <= set(signals)
    status = provider_purity.status(_purity_root(tmp_path))
    assert FAKE_KEY not in json.dumps(status)
    assert status["providers"]["demo"]["key_env_name_only"] == \
        "PURITY_TEST_KEY"


def test_catalogo_componenti_shadow() -> None:
    root = Path(__file__).resolve().parents[1]
    catalog = json.loads((root / "config/tool-catalog.json")
                         .read_text(encoding="utf-8"))
    entries = {e["id"]: e for e in catalog["entries"]}
    for entry_id in ("prompt-audit", "provider-purity"):
        assert entries[entry_id]["state"] == "shadow"
        assert entries[entry_id]["doc"] == \
            "docs/256-prompt-audit-provider-purity.md"
    assert entries["provider-purity"]["data_classes"] == ["public"]
    assert "secret" not in entries["prompt-audit"]["data_classes"]
    components = json.loads((root / "config/component-state.json")
                            .read_text(encoding="utf-8"))["components"]
    states = {c["id"]: c["state"] for c in components}
    assert states["prompt-audit"] == "shadow"
    assert states["provider-purity"] == "shadow"
    config = json.loads((root / "config/provider-purity.json")
                        .read_text(encoding="utf-8"))
    assert config["providers"] == {}  # nessun default, nessuna chiamata
