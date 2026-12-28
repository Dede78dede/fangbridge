"""Capability Card tipizzata + validatore (doc 86 §Capability Card canonica).

Fonte di verità del contratto: identità ``<dominio>.<capacita>`` + alias MCP
originale; tipo/provenienza; schema I/O tipizzato; evidenza operativa derivata
da outcome; policy hint; trigger di attivazione. Il validatore rifiuta card
incomplete. Nessuno schema multi-provider generico: un provider = una card.

Stdlib-only, frozen dataclass, determinista (nessun orologio nascosto, nessun
path assoluto: path e hash sono dati, non comportamento).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class CardKind(StrEnum):
    """Tipo/provenienza della capability (doc 86)."""

    NATIVE = "native"        # capacità interna CodeWhale/FangBridge
    MCP = "mcp"              # server MCP del catalogo
    SKILL = "skill"          # skill caricabile
    SUBAGENT = "subagent"    # sub-agente nativo CodeWhale/Fleet
    WORKFLOW = "workflow"    # topologia GoalFrame (sequenziale/parallelo/supervisor)
    PROVIDER = "provider"    # provider LLM free-pool


class RiskClass(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class DataClass(StrEnum):
    """Classe dati massima (allineata a free_pool.types.DataClass)."""

    PUBLIC = "public"
    INTERNAL = "internal"
    SECRET = "secret"


class ScopeLevel(StrEnum):
    """Scope minimo di attivazione (doc 86 §Scope configurazione)."""

    GLOBAL = "global"        # catalogo/policy base
    SHARED = "shared"        # profili (core-lite, coding, web, memoria, privilegiato)
    PROJECT = "project"      # override repo/workspace
    SESSION = "session"      # restrizione ulteriore agente/turno


_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]*\.[a-z0-9][a-z0-9_.-]*$")


class CardValidationError(ValueError):
    """Card incompleta/invalida: il registry la rifiuta (doc 86)."""


@dataclass(frozen=True, slots=True)
class IoSchema:
    """Schema I/O tipizzato, leggero e deterministico.

    ``inputs``/``outputs`` sono liste di campi ``nome:tipo``; ``tokens`` è la
    stima deterministica dello schema iniettato (gate p95 <= 5k).
    """

    inputs: tuple[str, ...] = ()
    outputs: tuple[str, ...] = ()
    tokens: int = 0


@dataclass(frozen=True, slots=True)
class Evidence:
    """Evidenza operativa da outcome (Sprint 50 ledger/outcome + contract test)."""

    success: int = 0
    failure: int = 0
    latency_ms_p50: int | None = None
    cost: str = "free"               # free | paid | unknown
    failure_modes: tuple[str, ...] = ()
    verified_on: str = ""            # ISO date dell'ultima verifica (o "" se mai)


@dataclass(frozen=True, slots=True)
class PolicyHint:
    """Hint di policy letti dalla policy unica card+matrice (doc 86 §Policy)."""

    risk: RiskClass = RiskClass.LOW
    side_effect: bool = False        # ha effetti collaterali (scrittura/processi/rete)
    min_scope: ScopeLevel = ScopeLevel.GLOBAL
    data_class: DataClass = DataClass.PUBLIC
    privileged: bool = False         # D mai core/auto: solo opt-in


@dataclass(frozen=True, slots=True)
class Trigger:
    """Trigger di attivazione deterministico (parole chiave + profilo/categoria)."""

    keywords: tuple[str, ...] = ()
    category: str = ""               # A..G della classifica (o "" per provider/agent)
    profile: str = ""                # core-lite | coding | web | memoria | privilegiato | ...


@dataclass(frozen=True, slots=True)
class CapabilityCard:
    """Card canonica. Immutabile; validata da :func:`validate_card`."""

    id: str                          # <dominio>.<capacita>  (es. "coding.fangbridge-diag")
    kind: CardKind
    aliases: tuple[str, ...] = ()    # alias/namespace MCP originale
    description: str = ""
    io: IoSchema = field(default_factory=IoSchema)
    evidence: Evidence = field(default_factory=Evidence)
    policy: PolicyHint = field(default_factory=PolicyHint)
    trigger: Trigger = field(default_factory=Trigger)
    source: str = ""                 # provenienza (catalogo|classifica|provider|subagent)
    source_hash: str = ""            # digest determinista della sorgente

    @property
    def domain(self) -> str:
        return self.id.partition(".")[0]

    @property
    def capability(self) -> str:
        return self.id.partition(".")[2]

    @property
    def enabled(self) -> bool:
        """Auto-ammissibile: non privilegiato, non escluso, scope non session-only."""
        if self.policy.privileged:
            return False
        return self.policy.min_scope is not ScopeLevel.SESSION


# ── validatore ──────────────────────────────────────────────────────────────
_REQUIRED_NONEMPTY = ("id", "description", "source")


def validate_card(card: CapabilityCard) -> None:
    """Valida la card; solleva :class:`CardValidationError` se incompleta.

    Rifiuta: id non in forma dominio.capacita, description vuota, source vuota,
    schema I/O senza campi e senza stima token, policy senza hint di rischio,
    kind sconosciuto, classi/scope fuori enum (già garantiti dai tipi).
    """
    problems: list[str] = []
    if not card.id or not _ID_RE.match(card.id):
        problems.append(f"id invalido o non in forma dominio.capacita: {card.id!r}")
    if not isinstance(card.kind, CardKind):
        problems.append(f"kind sconosciuto: {card.kind!r}")
    if not card.description.strip():
        problems.append("description vuota")
    if not card.source:
        problems.append("source vuota (provenienza obbligatoria)")
    if not card.io.inputs and not card.io.outputs:
        problems.append("schema I/O vuoto (nessun input né output)")
    if card.io.tokens <= 0:
        problems.append(f"stima token schema non positiva: {card.io.tokens}")
    if not card.policy.data_class or not card.policy.risk:
        problems.append("policy hint incompleto (risk/data_class)")
    if card.policy.privileged and card.policy.min_scope is ScopeLevel.GLOBAL:
        problems.append("card privilegiata con min_scope=global (viola: D mai core)")
    if problems:
        raise CardValidationError("; ".join(problems))


def validate_all(cards: list[CapabilityCard]) -> tuple[list[CapabilityCard], list[str]]:
    """Valida una lista; restituisce (card valide, errori con id)."""
    good: list[CapabilityCard] = []
    errors: list[str] = []
    for c in cards:
        try:
            validate_card(c)
            good.append(c)
        except CardValidationError as e:
            errors.append(f"{c.id}: {e}")
    return good, errors


# ── serializzazione determinista (per snapshot/audit) ──────────────────────
def card_to_dict(card: CapabilityCard) -> dict[str, Any]:
    return {
        "id": card.id,
        "kind": card.kind.value,
        "aliases": list(card.aliases),
        "description": card.description,
        "io": {"inputs": list(card.io.inputs), "outputs": list(card.io.outputs),
               "tokens": card.io.tokens},
        "evidence": {
            "success": card.evidence.success,
            "failure": card.evidence.failure,
            "latency_ms_p50": card.evidence.latency_ms_p50,
            "cost": card.evidence.cost,
            "failure_modes": list(card.evidence.failure_modes),
            "verified_on": card.evidence.verified_on,
        },
        "policy": {
            "risk": card.policy.risk.value,
            "side_effect": card.policy.side_effect,
            "min_scope": card.policy.min_scope.value,
            "data_class": card.policy.data_class.value,
            "privileged": card.policy.privileged,
        },
        "trigger": {
            "keywords": list(card.trigger.keywords),
            "category": card.trigger.category,
            "profile": card.trigger.profile,
        },
        "source": card.source,
        "source_hash": card.source_hash,
    }
