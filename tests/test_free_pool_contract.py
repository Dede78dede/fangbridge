"""Contract test Fase 50 (50.6) — schema risposta provider mock + smoke live opt-in.

- ``test_provider_response_schema_and_extraction``: la risposta mock rispetta il
  contratto OpenAI-compatibile (``choices[0].message.content``, ``usage``) e
  ``FreePool.chat`` la estrae correttamente nel ``ChatResult``.
- ``test_smoke_live_public_opt_in``: smoke reale verso OVH anonimo, SOLO prompt
  pubblico e SOLO con ``FANG_FREE_POOL_SMOKE=1`` (default off, fuori CI).
"""
from __future__ import annotations

import os
from typing import Any

import pytest

from fangbridge.free_pool import (
    Alias,
    ChatRequest,
    DataClass,
    FreePool,
    Ledger,
    Outcome,
    Provider,
    Quota,
    load_config,
)

# Schema canonico della risposta di un provider OpenAI-compatibile (mock).
_MOCK_200: dict[str, Any] = {
    "choices": [{"message": {"role": "assistant", "content": "OK"}}],
    "usage": {"prompt_tokens": 11, "completion_tokens": 3},
}


def _provider(name: str = "mock") -> Provider:
    return Provider(
        name=name, model="mock-model", base_url="https://mock.example/v1",
        api_key_env=None, free=True, max_data_class=DataClass.PUBLIC,
        quota=Quota(verified_on="2026-12-22"))


def test_provider_response_schema_and_extraction() -> None:
    def tx(p: Provider, messages: tuple[dict[str, str], ...],
           max_tokens: int, timeout_s: float) -> tuple[int, dict[str, Any]]:
        return 200, _MOCK_200

    pool = FreePool(
        aliases={Alias.MAINTENANCE: ("mock",)},
        providers={"mock": _provider()},
        ledger=Ledger(),
        transport=tx,
    )
    res = pool.chat(ChatRequest(
        alias=Alias.MAINTENANCE,
        messages=({"role": "user", "content": "ping"},)))
    # Schema contratto: scelta unica con content non vuoto + usage numerico.
    assert _MOCK_200["choices"][0]["message"]["content"]
    assert res.provider == "mock"
    assert res.text == "OK"
    assert res.tokens_in == 11 and res.tokens_out == 3
    pool.record_outcome(res.call_id, Outcome.SUCCESS)
    rows = pool.ledger.db.execute(
        "SELECT outcome FROM calls WHERE id=?", (res.call_id,)).fetchone()
    assert rows[0] == "success"


@pytest.mark.skipif(
    not os.environ.get("FANG_FREE_POOL_SMOKE"),
    reason="smoke live opt-in (FANG_FREE_POOL_SMOKE=1), fuori CI")
def test_smoke_live_public_opt_in() -> None:
    # Solo prompt pubblico verso OVH anonimo (nessuna chiave). Off di default.
    ovh = load_config().providers.get("ovh-anon")
    assert ovh is not None and ovh.free and ovh.api_key_env is None
    pool = FreePool(
        aliases={Alias.MAINTENANCE: ("ovh-anon",)},
        providers={"ovh-anon": ovh},
        ledger=Ledger(),
    )
    res = pool.chat(ChatRequest(
        alias=Alias.MAINTENANCE,
        messages=({"role": "user", "content": "Rispondi solo con: OK"},),
        data_class=DataClass.PUBLIC, max_tokens=8, purpose="smoke-contract"))
    assert res.provider == "ovh-anon"
    assert isinstance(res.text, str)
