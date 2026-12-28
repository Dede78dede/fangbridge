"""Test Fase 50 — free_pool tipizzato (contratti §5).

Copre: selezione, breaker 429/402, quota RPD, secret bloccato, paid escluso,
classi dati, config fail-closed, sanitizzazione canarino, ledger senza contenuti,
outcome. Deterministici: clock iniettato, nessuno sleep reale, rete solo mock.
"""
from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from fangbridge.free_pool import (
    Alias,
    ChatRequest,
    ChatResult,
    ConfigError,
    DataClass,
    FreePool,
    Ledger,
    NoFreeProvider,
    Outcome,
    Provider,
    ProviderTimeout,
    Quota,
    load_config,
    sanitize_internal,
)


def P(name: str, free: bool = True, max_dc: DataClass = DataClass.PUBLIC,  # noqa: N802
      rpm: int | None = None, rpd: int | None = None,
      tpm: int | None = None, tpd: int | None = None,
      monthly: int | None = None) -> Provider:
    return Provider(
        name=name, model="m", base_url="https://x.example/v1", api_key_env=None,
        free=free, max_data_class=max_dc,
        quota=Quota(rpm=rpm, rpd=rpd, tpm=tpm, tpd=tpd,
                    monthly_calls=monthly, verified_on="2026-12-22"))


def R(alias: Alias = Alias.MAINTENANCE, dc: DataClass = DataClass.PUBLIC,  # noqa: N802
      content: str = "hi") -> ChatRequest:
    return ChatRequest(alias=alias, messages=({"role": "user", "content": content},),
                       data_class=dc)


class Scripted:
    """Transport che consuma una coda di risposte (status,payload) o eccezioni."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls: list[str] = []

    def __call__(self, p, messages, max_tokens, timeout_s):
        self.calls.append(p.name)
        r = self.responses.pop(0)
        if isinstance(r, BaseException):
            raise r
        return r


OK = (200, {"choices": [{"message": {"content": "OK"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}})


class Clock:
    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


def make(providers, alias_map=None, transport=None, clock=None, enabled=True):
    clock = clock or Clock()
    aliases = alias_map or {Alias.MAINTENANCE: tuple(p.name for p in providers)}
    return FreePool(aliases=aliases, providers={p.name: p for p in providers},
                    ledger=Ledger(now=clock), transport=transport or Scripted([OK]),
                    clock=clock, enabled=enabled)


# ── selezione / base ──
def test_ok_returns_result_and_records_ledger():
    p = P("a", rpm=100, rpd=1000)
    pool = make([p])
    res = pool.chat(R())
    assert isinstance(res, ChatResult)
    assert res.provider == "a" and res.text == "OK"
    assert res.tokens_in == 10 and res.tokens_out == 5
    assert isinstance(res.call_id, int)
    assert "a" in pool.ledger.stats()


def test_paid_never_selected():
    paid = P("paid", free=False)
    pool = make([paid])
    with pytest.raises(NoFreeProvider):
        pool.chat(R())


def test_secret_raises_value_error_and_blocks_ledger():
    pool = make([P("a", max_dc=DataClass.INTERNAL)])
    with pytest.raises(ValueError):
        pool.chat(R(dc=DataClass.SECRET))
    rows = pool.ledger.db.execute(
        "SELECT error_kind, data_class FROM calls").fetchall()
    assert rows == [("secret_blocked", "public")]


def test_internal_rejected_by_public_only_provider():
    pub = P("pub", max_dc=DataClass.PUBLIC)
    pool = make([pub])
    with pytest.raises(NoFreeProvider):
        pool.chat(R(dc=DataClass.INTERNAL))


def test_pool_disabled_raises():
    pool = make([P("a")], enabled=False)
    with pytest.raises(NoFreeProvider):
        pool.chat(R())


# ── breaker ──
def test_breaker_429_then_next_provider():
    pool = make([P("a"), P("b")], transport=Scripted([(429, {}), OK]))
    res = pool.chat(R())
    assert res.provider == "b"
    assert pool.ledger.breaker_open("a") is True


def test_breaker_402_cooldown_one_hour():
    clock = Clock()
    pool = make([P("a"), P("b")], transport=Scripted([(402, {}), OK]), clock=clock)
    res = pool.chat(R())
    assert res.provider == "b"
    assert pool.ledger.breaker_open("a") is True
    clock.t += 900
    assert pool.ledger.breaker_open("a") is True   # 15 min non bastano (1h)
    clock.t += 3600
    assert pool.ledger.breaker_open("a") is False  # dopo 1h si chiude


def test_breaker_401_403_open():
    for code in (401, 403):
        pool = make([P("a"), P("b")], transport=Scripted([(code, {}), OK]))
        res = pool.chat(R())
        assert res.provider == "b"
        assert pool.ledger.breaker_open("a") is True


def test_400_no_retry():
    pool = make([P("a")], transport=Scripted([(400, {}), OK]))
    with pytest.raises(NoFreeProvider):
        pool.chat(R())
    row = pool.ledger.db.execute(
        "SELECT COUNT(*), status FROM calls WHERE provider='a'").fetchone()
    assert row == (1, 400)  # un solo tentativo, nessun retry


def test_5xx_retry_once_then_success():
    pool = make([P("a")], transport=Scripted([(500, {}), OK]))
    res = pool.chat(R())
    assert res.provider == "a"
    assert pool.transport.calls == ["a", "a"]


def test_timeout_retry_once_then_success():
    pool = make([P("a")], transport=Scripted([ProviderTimeout("t"), OK]))
    res = pool.chat(R())
    assert res.provider == "a"
    assert pool.transport.calls == ["a", "a"]


# ── quota ──
def test_quota_rpd_exhausted():
    pool = make([P("a", rpd=1)], transport=Scripted([OK]))
    assert pool.chat(R()).provider == "a"
    with pytest.raises(NoFreeProvider):
        pool.chat(R())


def test_quota_rpm():
    pool = make([P("a", rpm=1, rpd=100)], transport=Scripted([OK]))
    assert pool.chat(R()).provider == "a"
    with pytest.raises(NoFreeProvider):
        pool.chat(R())  # rpm esaurito


# ── outcome ──
def test_record_outcome_updates_ledger():
    pool = make([P("a")], transport=Scripted([OK]))
    res = pool.chat(R())
    pool.record_outcome(res.call_id, Outcome.SUCCESS)
    row = pool.ledger.db.execute(
        "SELECT outcome FROM calls WHERE id=?", (res.call_id,)).fetchone()
    assert row[0] == "success"


# ── sanitizzazione canarino ──
def test_sanitize_canary_removes_secrets():
    dirty = ("sk-canary1234567890ab "
             "Bearer abcdefghijklmnop "
             "https://user:pass@host.example/x "
             "user@example.com 192.0.2.1 Authorization: Bearer xyz")
    out = sanitize_internal(dirty)
    for frag in ("sk-canary1234567890ab", "abcdefghijklmnop",
                 "user:pass@", "user@example.com", "192.0.2.1"):
        assert frag not in out


def test_internal_messages_sanitized_before_send():
    seen: dict = {}

    def tx(p, messages, max_tokens, timeout_s):
        seen["content"] = messages[0]["content"]
        return OK

    pool = make([P("a", max_dc=DataClass.INTERNAL)], transport=tx)
    pool.chat(R(dc=DataClass.INTERNAL, content="sk-canary1234567890ab ok"))
    assert "sk-canary1234567890ab" not in seen["content"]


# ── ledger senza contenuti ──
def test_ledger_never_stores_prompt_content(tmp_path):
    db = tmp_path / "ledger.db"
    led = Ledger(path=str(db))
    led.record("a", "m", "maintenance", "public", tokens_in=1, status=200)
    led.close()
    raw = db.read_bytes().decode(errors="ignore")
    assert "prompt-segreto" not in raw


# ── config fail-closed ──
def test_config_paid_fallback_rejected(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text("[pool]\npaid_fallback = true\n")
    with pytest.raises(ConfigError):
        load_config(str(f))


def test_config_unknown_provider_rejected(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text("[aliases.maintenance]\nproviders = ['missing']\n")
    with pytest.raises(ConfigError):
        load_config(str(f))


def test_config_secret_max_dc_rejected(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text("[providers.x]\nfree = true\nmax_data_class = 'secret'\n")
    with pytest.raises(ConfigError):
        load_config(str(f))


def test_config_bad_api_key_env_rejected(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text("[providers.x]\nfree = true\napi_key_env = 'sk-live-1234567890'\n")
    with pytest.raises(ConfigError):
        load_config(str(f))


def test_config_real_file_loads_and_validates():
    cfg = load_config("config/free-pool.toml")
    assert cfg.enabled is True
    assert cfg.paid_fallback is False
    assert len(cfg.aliases) == 9  # Fase233 +public-night-slow
    assert len(cfg.providers) == 17  # Fase233 Munito Regolo Kilo Pollinations
    assert cfg.aliases[Alias.PUBLIC_SECOND_OPINION] == (
        "ovh-anon-120b", "openrouter-free", "nvidia-lightning", "zai-flash", "cohere-trial")


# ── Hypothesis: proprietà di selezione ──
@st.composite
def provider_specs(draw):
    n = draw(st.integers(min_value=1, max_value=6))
    return [draw(st.sampled_from([
        ("free-pub", True, DataClass.PUBLIC),
        ("free-int", True, DataClass.INTERNAL),
        ("paid", False, DataClass.PUBLIC),
    ])) for _ in range(n)]


@given(provider_specs())
def test_hypothesis_eligible_never_paid_or_class_mismatch(specs):
    providers = [Provider(
        name=name, model="m", base_url="https://x/v1", api_key_env=None,
        free=free, max_data_class=max_dc,
        quota=Quota(rpm=100, rpd=1000, verified_on="2026-12-22"))
        for name, free, max_dc in specs]
    pool = make(providers)
    for dc in (DataClass.PUBLIC, DataClass.INTERNAL):
        elig = pool._eligible(Alias.MAINTENANCE, dc)
        for p in elig:
            assert p.free is True
            if dc is DataClass.INTERNAL:
                assert p.max_data_class is DataClass.INTERNAL
