"""Policy due punti, fonte unica card+matrice (doc 86 §Policy due punti).

1. **Selezione** (:class:`SelectionPolicy`): deriva MaxRisk/DenyTools/
   RequireScopes da card + categoria/profilo. Privilegiati D mai core/auto,
   solo opt-in.
2. **Admission gate** (:class:`AdmissionGate`): ALLOW/PROMPT/DENY strutturale
   sopra il gate L1 esistente; audit JSONL senza segreti/prompt.

Divergenza selezione/esecuzione = bug da test (``test coerenza``), non
comportamento accettato: entrambi leggono la stessa card e la stessa matrice.
Il gate è strutturale: non interpreta il prompt (immune a prompt-injection),
decide solo su card.policy + scope + strumento richiesto.
"""
from __future__ import annotations

import json
import re
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from fangbridge.capability.contract import (
    CapabilityCard,
    DataClass,
    RiskClass,
    ScopeLevel,
)

_SECRET_RE = re.compile(
    r'(?i)(api[_-]?key|token|secret|password|passwd|authorization|'
    r'client_secret|authtoken|bearer)\s*([:=]\s*["\']?)\S+'
)


def _redact(text: str) -> str:
    return _SECRET_RE.sub(r"\1\2<REDACTED>", text)


class PolicyDecision(StrEnum):
    ALLOW = "ALLOW"
    PROMPT = "PROMPT"
    DENY = "DENY"


@dataclass(frozen=True, slots=True)
class SelectionDecision:
    card: CapabilityCard
    allowed: bool
    reason: str


@dataclass(frozen=True, slots=True)
class AdmissionDecision:
    card: CapabilityCard
    tool: str
    decision: PolicyDecision
    reason: str
    decision_id: str
    scope: ScopeLevel
    requested_scope: ScopeLevel


# ── matrice selezione: privilegiati mai core/auto ──────────────────────────
_DENY_PRIVILEGED_AUTO = "privileged: solo opt-in, mai core/auto"
_DENY_SESSION_ONLY = "min_scope=session: richiede scope sessione esplicito"


class SelectionPolicy:
    """Selezione deterministica: chi può essere auto-scelti dalla discovery."""

    def allow_auto(self, card: CapabilityCard) -> SelectionDecision:
        if card.policy.privileged:
            return SelectionDecision(card, False, _DENY_PRIVILEGED_AUTO)
        if card.policy.min_scope is ScopeLevel.SESSION:
            return SelectionDecision(card, False, _DENY_SESSION_ONLY)
        if card.policy.data_class is DataClass.SECRET:
            return SelectionDecision(card, False, "data_class=secret mai esce")
        if card.policy.risk is RiskClass.HIGH and card.policy.side_effect:
            return SelectionDecision(card, False, "high-risk side-effect: gate obbligatorio")
        return SelectionDecision(card, True, "ok")

    def allow_in_scope(self, card: CapabilityCard, scope: ScopeLevel) -> SelectionDecision:
        """Selezione con scope: il privilegio non si allarga mai (doc 86 §Scope)."""
        auto = self.allow_auto(card)
        if not auto.allowed:
            return auto
        if _scope_rank(card.policy.min_scope) > _scope_rank(scope):
            return SelectionDecision(
                card, False,
                f"min_scope={card.policy.min_scope.value} > scope={scope.value}")
        return SelectionDecision(card, True, "ok")


def _scope_rank(scope: ScopeLevel) -> int:
    return {"global": 0, "shared": 1, "project": 2, "session": 3}[scope.value]


# ── admission gate ALLOW/PROMPT/DENY sopra L1 ──────────────────────────────
class AdmissionGate:
    """Gate strutturale. Non legge il contenuto del prompt (solo metadati
    tool/card/scope): un documento iniettato non può cambiare la decisione."""

    def __init__(self, audit_path: str | Path | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self._audit_path = Path(audit_path) if audit_path else None
        self._clock = clock

    def decide(
        self,
        card: CapabilityCard,
        tool: str = "",
        scope: ScopeLevel = ScopeLevel.GLOBAL,
        opt_in: bool = False,
    ) -> AdmissionDecision:
        did = uuid.uuid4().hex[:12]
        raw = self._evaluate(card, tool, scope, opt_in)
        decision = AdmissionDecision(
            card=raw.card, tool=raw.tool, decision=raw.decision,
            reason=raw.reason, decision_id=did, scope=raw.scope,
            requested_scope=raw.requested_scope)
        self._audit(decision, did)
        return decision

    def _evaluate(
        self,
        card: CapabilityCard,
        tool: str,
        scope: ScopeLevel,
        opt_in: bool,
    ) -> AdmissionDecision:
        if card.policy.data_class is DataClass.SECRET:
            return AdmissionDecision(card, tool, PolicyDecision.DENY,
                                     "data_class=secret", decision_id="", scope=scope,
                                     requested_scope=card.policy.min_scope)
        if card.policy.privileged:
            if not opt_in:
                return AdmissionDecision(card, tool, PolicyDecision.DENY,
                                         _DENY_PRIVILEGED_AUTO, decision_id="",
                                         scope=scope,
                                         requested_scope=card.policy.min_scope)
            return AdmissionDecision(card, tool, PolicyDecision.PROMPT,
                                     "privileged opt-in: approvazione esplicita richiesta",
                                     decision_id="", scope=scope,
                                     requested_scope=card.policy.min_scope)
        if _scope_rank(card.policy.min_scope) > _scope_rank(scope):
            return AdmissionDecision(
                card, tool, PolicyDecision.DENY,
                f"min_scope={card.policy.min_scope.value} > scope={scope.value}",
                decision_id="", scope=scope, requested_scope=card.policy.min_scope)
        if card.policy.side_effect and card.policy.risk is RiskClass.HIGH:
            return AdmissionDecision(card, tool, PolicyDecision.PROMPT,
                                     "high-risk side-effect: conferma richiesta",
                                     decision_id="", scope=scope,
                                     requested_scope=card.policy.min_scope)
        if card.policy.side_effect and scope is ScopeLevel.SESSION and tool and _is_destructive(tool):
            return AdmissionDecision(card, tool, PolicyDecision.PROMPT,
                                     "destructive in session: conferma richiesta",
                                     decision_id="", scope=scope,
                                     requested_scope=card.policy.min_scope)
        return AdmissionDecision(card, tool, PolicyDecision.ALLOW, "ok",
                                 decision_id="", scope=scope,
                                 requested_scope=card.policy.min_scope)

    def _audit(self, decision: AdmissionDecision, did: str) -> None:
        # audit per nome, mai valori: nessun prompt, nessun segreto.
        if self._audit_path is None:
            return
        rec = {
            "ts": self._clock(),
            "decision_id": did,
            "event": "admission_gate",
            "card": _redact(decision.card.id),
            "kind": decision.card.kind.value,
            "tool": _redact(decision.tool),
            "decision": decision.decision.value,
            "reason": _redact(decision.reason),
            "scope": decision.scope.value,
            "requested_scope": decision.requested_scope.value,
        }
        line = json.dumps(rec, ensure_ascii=False, sort_keys=True)
        try:
            with self._audit_path.open("a") as f:
                f.write(line + "\n")
        except OSError:
            return  # audit fail-open: mai bloccare il percorso principale


_DESTRUCTIVE = frozenset({
    "rm", "delete", "drop", "truncate", "purge", "format", "uninstall",
    "remove", "kill", "reboot", "shutdown",
})


def _is_destructive(tool: str) -> bool:
    t = tool.lower()
    return any(k in t for k in _DESTRUCTIVE)
