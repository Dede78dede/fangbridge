"""Test Fase 51 — wiring free_pool (offline, deterministici).

Copre: alias nome env (CLOUDFLARE_API_TOKEN -> CLOUDFLARE_API_KEY), risoluzione
placeholder {ACCOUNT_ID} del base_url Cloudflare, estrazione Neurons dalla
risposta, quota Neurons/giorno, capability card minime (struttura dati, nessun
framework). Nessuna rete: env e payload solo in memoria.
"""
from __future__ import annotations

import json
import pathlib

import pytest

from fangbridge.free_pool import (
    Alias,
    ChatRequest,
    DataClass,
    FreePool,
    Ledger,
    NoFreeProvider,
    Provider,
    ProviderTransportError,
    Quota,
    load_config,
)
from fangbridge.free_pool.pool import (
    ENV_ALIASES,
    _env_value,
    _extract_neurons,
    _resolve_base_url,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _cf() -> Provider:
    return Provider(
        name="cloudflare", model="@cf/x", free=True, max_data_class=DataClass.PUBLIC,
        base_url="https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/v1",
        api_key_env="CLOUDFLARE_API_TOKEN",
        quota=Quota(neurons_daily=10_000.0, verified_on="2026-12-22"))


# ── alias nome env ──
def test_env_alias_resolves_token_to_key(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_API_KEY", "v")
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    assert ENV_ALIASES["CLOUDFLARE_API_TOKEN"] == "CLOUDFLARE_API_KEY"
    assert _env_value("CLOUDFLARE_API_TOKEN") == "v"


def test_env_alias_prefers_direct_name(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "direct")
    monkeypatch.setenv("CLOUDFLARE_API_KEY", "alias")
    assert _env_value("CLOUDFLARE_API_TOKEN") == "direct"


def test_env_value_none_when_absent(monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_KEY", raising=False)
    assert _env_value("CLOUDFLARE_API_TOKEN") is None
    assert _env_value(None) is None


# ── base_url template ──
def test_base_url_account_id_resolved(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acct123")
    url = _resolve_base_url(_cf())
    assert "{ACCOUNT_ID}" not in url
    assert "acct123/ai/v1" in url


def test_base_url_missing_account_id_raises(monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    with pytest.raises(ProviderTransportError):
        _resolve_base_url(_cf())


def test_base_url_no_template_unchanged():
    p = Provider(name="x", model="m", base_url="https://x.example/v1",
                 api_key_env=None, free=True, max_data_class=DataClass.PUBLIC,
                 quota=Quota())
    assert _resolve_base_url(p) == "https://x.example/v1"


# ── estrazione Neurons ──
def test_extract_neurons_openai_compat_usage():
    payload = {"choices": [{"message": {"content": "OK"}}],
               "usage": {"prompt_tokens": 13, "completion_tokens": 8,
                         "neurons": 0.3627}}
    assert _extract_neurons(payload) == pytest.approx(0.3627)


def test_extract_neurons_native_neuron_count():
    payload = {"result": {"usage": {"neuron_count": 5}}}
    assert _extract_neurons(payload) == pytest.approx(5.0)


def test_extract_neurons_absent_returns_none():
    assert _extract_neurons({"usage": {"prompt_tokens": 1}}) is None
    assert _extract_neurons(None) is None


# ── quota Neurons/giorno ──
def test_neurons_daily_blocks_after_limit():
    p = _cf()
    ledger = Ledger()
    ledger.record("cloudflare", p.model, "maintenance", "public",
                  status=200, neurons=10_000.0)
    pool = FreePool(
        aliases={Alias.MAINTENANCE: ("cloudflare",)},
        providers={"cloudflare": p}, ledger=ledger,
        transport=lambda *a: (200, {"choices": [{"message": {"content": "OK"}}],
                                     "usage": {"prompt_tokens": 1,
                                               "completion_tokens": 1,
                                               "neurons": 0.1}}))
    with pytest.raises(NoFreeProvider):
        pool.chat(ChatRequest(alias=Alias.MAINTENANCE,
                              messages=({"role": "user", "content": "hi"},)))


def test_neurons_recorded_on_success():
    p = _cf()
    payload = {"choices": [{"message": {"content": "OK"}}],
               "usage": {"prompt_tokens": 1, "completion_tokens": 1,
                         "neurons": 0.25}}
    pool = FreePool(
        aliases={Alias.MAINTENANCE: ("cloudflare",)},
        providers={"cloudflare": p}, ledger=Ledger(),
        transport=lambda *a: (200, payload))
    res = pool.chat(ChatRequest(alias=Alias.MAINTENANCE,
                                messages=({"role": "user", "content": "hi"},)))
    row = pool.ledger.db.execute(
        "SELECT neurons FROM calls WHERE id=?", (res.call_id,)).fetchone()
    assert row[0] == pytest.approx(0.25)


# ── config reale: neurons_daily caricato ──
def test_config_cloudflare_neurons_daily_loaded():
    cfg = load_config("config/free-pool.toml")
    cf = cfg.providers["cloudflare"]
    assert cf.quota.neurons_daily == 10_000.0
    assert cf.api_key_env == "CLOUDFLARE_API_TOKEN"  # richiesto dal config
    assert ENV_ALIASES.get(cf.api_key_env) == "CLOUDFLARE_API_KEY"


# ── capability card minime: struttura dati, nessun framework ──
_REQUIRED = {"id", "kind", "server", "data_class", "policy_hint",
             "contract_test_evidence", "verified_on"}


def test_capability_cards_present_and_minimal():
    data = json.loads((ROOT / "config/free-pool.capabilities.json").read_text())
    cards = data["cards"]
    assert len(cards) == 4
    ids = [c["id"] for c in cards]
    assert ids == ["provider.groq", "provider.cloudflare",
                   "provider.openrouter-free", "mcp.context7"]
    for c in cards:
        assert set(c) >= _REQUIRED, c["id"]
        assert c["data_class"] == "public", c["id"]
