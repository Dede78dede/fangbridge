"""Scope configurazione (doc 86 §Scope configurazione).

Livelli: ``global`` (catalogo/policy base) < ``shared`` (profili) < ``project``
(override repo) < ``session`` (restrizione agente/turno).

Regola dura: una restrizione può solo **restringere** — non allargare mai i
privilegi senza gate. Config malformata = errore esplicito (``ScopeError``).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import tomllib

from fangbridge.capability.contract import CapabilityCard, ScopeLevel


class ScopeError(ValueError):
    """Configurazione scope invalida o tentativo di allargare privilegi."""


_RANK: dict[ScopeLevel, int] = {
    ScopeLevel.GLOBAL: 0,
    ScopeLevel.SHARED: 1,
    ScopeLevel.PROJECT: 2,
    ScopeLevel.SESSION: 3,
}


@dataclass(frozen=True, slots=True)
class ScopeConfig:
    """Allowlist per livello. ``profiles`` vuoto = nessun profilo (fail-closed).

    Ogni livello elenca i profili consentiti e un eventuale allowlist di id
    privilegiati espliciti (opt-in). La restrizione è intersezione: un livello
    più basso non può contenere elementi assenti dal livello più alto.
    """

    global_profiles: frozenset[str] = frozenset()
    shared_profiles: frozenset[str] = frozenset()
    project_profiles: frozenset[str] = frozenset()
    session_profiles: frozenset[str] = frozenset()
    opt_in_ids: frozenset[str] = frozenset()   # id privilegiati espliciti (D)

    def profiles_for(self, level: ScopeLevel) -> frozenset[str]:
        return {
            ScopeLevel.GLOBAL: self.global_profiles,
            ScopeLevel.SHARED: self.shared_profiles,
            ScopeLevel.PROJECT: self.project_profiles,
            ScopeLevel.SESSION: self.session_profiles,
        }[level]

    def allows(self, card: CapabilityCard, scope: ScopeLevel) -> bool:
        """La card è ammessa a questo scope? Restrizione pura, mai allargamento."""
        if card.policy.privileged:
            return card.id in self.opt_in_ids
        profile = card.trigger.profile or card.domain
        return profile in self.profiles_for(scope)


def load_scope_config(path: str | Path) -> ScopeConfig:
    """Carica e valida la config TOML. Solleva :class:`ScopeError` se malformata."""
    try:
        with open(path, "rb") as f:
            raw = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ScopeError(f"scope config illeggibile: {e}") from e

    levels: dict[ScopeLevel, frozenset[str]] = {}
    for key, lvl in (("global", ScopeLevel.GLOBAL), ("shared", ScopeLevel.SHARED),
                     ("project", ScopeLevel.PROJECT), ("session", ScopeLevel.SESSION)):
        sec = raw.get(key)
        profiles = frozenset(str(x) for x in (sec.get("profiles", []) if isinstance(sec, dict) else []))
        levels[lvl] = profiles

    # regola di restrizione: ogni livello ⊆ livello superiore
    chain = [ScopeLevel.GLOBAL, ScopeLevel.SHARED, ScopeLevel.PROJECT, ScopeLevel.SESSION]
    for upper, lower in zip(chain, chain[1:], strict=False):
        extra = levels[lower] - levels[upper]
        if extra:
            raise ScopeError(
                f"scope {lower.value} allarga privilegi rispetto a {upper.value}: "
                f"{sorted(extra)} (mai allargare senza gate)")

    opt_in = raw.get("opt_in") or {}
    opt_ids = frozenset(str(x) for x in opt_in.get("ids", [])) if isinstance(opt_in, dict) else frozenset()

    return ScopeConfig(
        global_profiles=levels[ScopeLevel.GLOBAL],
        shared_profiles=levels[ScopeLevel.SHARED],
        project_profiles=levels[ScopeLevel.PROJECT],
        session_profiles=levels[ScopeLevel.SESSION],
        opt_in_ids=opt_ids,
    )


def default_scope_config() -> ScopeConfig:
    """Default core-lite + coding/web/memoria: D privilegiato fuori."""
    return ScopeConfig(
        global_profiles=frozenset({"core-lite", "coding", "web", "memoria", "matematica", "nicchia"}),
        shared_profiles=frozenset({"core-lite", "coding", "web", "memoria"}),
        project_profiles=frozenset({"core-lite", "coding", "web"}),
        session_profiles=frozenset({"core-lite"}),
        opt_in_ids=frozenset(),
    )
