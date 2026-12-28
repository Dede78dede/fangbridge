"""Fase64 router qualita/costo/latenza: scoring deterministico shadow.

Nessun ML, nessun paid fallback. Score da health ledger + quota/context
provider. Wiring opt-in: default ordinamento config invariato finche
eval reale non batte baseline e operator non approva live.
"""
from __future__ import annotations

from dataclasses import dataclass

from fangbridge.free_pool.types import Alias, DataClass, Provider


@dataclass(frozen=True, slots=True)
class ProviderHealth:
    provider: str
    calls: int = 0
    success: int = 0
    quality_fail: int = 0
    errors: int = 0
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    tokens: int = 0


@dataclass(frozen=True, slots=True)
class ScoredProvider:
    provider: Provider
    score: float
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SubagentProfile:
    name: str
    alias: Alias
    data_class: DataClass
    max_context_tokens: int
    max_output_tokens: int
    tool_schema_budget: int
    verifier_alias: Alias | None
    escalation: str


SUBAGENT_PROFILES: dict[str, SubagentProfile] = {
    "explorer-public": SubagentProfile(
        "explorer-public", Alias.CODE_PUBLIC_FAST, DataClass.PUBLIC,
        16000, 1200, 2500, Alias.REVIEW_PUBLIC,
        "free-stronger -> stop/gate operator, mai paid silenzioso"),
    "worker-public": SubagentProfile(
        "worker-public", Alias.CODE_PUBLIC_FAST, DataClass.PUBLIC,
        24000, 2000, 3500, Alias.REVIEW_PUBLIC,
        "verifier fail -> review-public -> stop/gate operator"),
    "review-public": SubagentProfile(
        "review-public", Alias.REVIEW_PUBLIC, DataClass.PUBLIC,
        32000, 1600, 2000, Alias.GUARD,
        "disaccordo -> public-second-opinion -> stop/gate operator"),
    "vision-public": SubagentProfile(
        "vision-public", Alias.VISION_PUBLIC, DataClass.PUBLIC,
        8000, 800, 1500, Alias.REVIEW_PUBLIC,
        "429/quality fail -> stop, nessun fallback vision paid"),
    "emergency-public": SubagentProfile(
        "emergency-public", Alias.EMERGENCY_PUBLIC, DataClass.PUBLIC,
        12000, 1000, 2000, Alias.GUARD,
        "solo continuita public, poi gate operator"),
}


def score_provider(provider: Provider, health: ProviderHealth | None,
                   *, context_tokens: int = 0, require_tool_calling: bool = False,
                   tool_calling: bool | None = None) -> ScoredProvider:
    """Score 0..100 circa: qualita 40, latenza 25, quota/costo 20, contesto 15."""
    reasons: list[str] = []
    if not provider.free:
        return ScoredProvider(provider, -1000.0, ("paid escluso",))
    if provider.max_context_tokens and context_tokens > provider.max_context_tokens:
        return ScoredProvider(provider, -1000.0, ("contesto oltre limite provider",))
    if require_tool_calling and tool_calling is False:
        return ScoredProvider(provider, -1000.0, ("tool-calling assente",))

    h = health or ProviderHealth(provider.name)
    if h.calls:
        success_rate = h.success / h.calls
        quality_rate = 1.0 - (h.quality_fail / max(1, h.success + h.quality_fail))
        quality = 40.0 * (0.6 * success_rate + 0.4 * quality_rate)
        reasons.append(f"health calls={h.calls} success={success_rate:.2f}")
    else:
        quality = 24.0  # prior neutro, non premia ignoto sopra provato buono
        reasons.append("health ignota prior neutro")

    p95 = h.latency_p95_ms or h.latency_p50_ms
    if p95 is None:
        latency = 12.5
        reasons.append("latenza ignota")
    elif p95 <= 1000:
        latency = 25.0
    elif p95 <= 3000:
        latency = 20.0
    elif p95 <= 8000:
        latency = 13.0
    elif p95 <= 20000:
        latency = 7.0
    else:
        latency = 2.0
    reasons.append(f"latenza p95={p95}")

    rpd = provider.quota.rpd or 0
    rpm = provider.quota.rpm or 0
    quota = 20.0 if rpd >= 500 else 16.0 if rpd >= 200 else 12.0 if rpd >= 100 else 8.0 if rpd else 10.0
    if rpm and rpm <= 2:
        quota -= 4.0
        reasons.append("rpm molto basso")
    reasons.append(f"quota rpd={rpd or 'ignota'} costo=free")

    ctx = provider.max_context_tokens or 32768
    context = 15.0 if ctx >= 64000 else 12.0 if ctx >= 32000 else 9.0 if ctx >= 16000 else 5.0
    reasons.append(f"contesto max={ctx}")
    return ScoredProvider(provider, round(quality + latency + quota + context, 3),
                          tuple(reasons))


def rank_providers(providers: list[Provider],
                   health: dict[str, ProviderHealth], *,
                   context_tokens: int = 0) -> list[ScoredProvider]:
    scored = [score_provider(p, health.get(p.name), context_tokens=context_tokens)
              for p in providers]
    return sorted((s for s in scored if s.score > -1000),
                  key=lambda s: s.score, reverse=True)
