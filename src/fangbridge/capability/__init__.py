"""Capability discovery (doc 86) — contratto, registry, router, policy, scope, eval.

Adattamento low-RAM deterministico del piano di operator. Niente vector DB,
niente embedding, niente LLM-router, niente schema multi-provider generico
in questa sotto-fase (Fase 53 confronta retrieval dentro lo stadio 1).
"""
from __future__ import annotations

from fangbridge.capability.contract import (
    CapabilityCard,
    CardKind,
    CardValidationError,
    DataClass,
    Evidence,
    IoSchema,
    PolicyHint,
    RiskClass,
    ScopeLevel,
    Trigger,
    validate_card,
)
from fangbridge.capability.discovery import (
    CapabilityIndex,
    DiscoveryResult,
    discovery_pipeline,
)
from fangbridge.capability.policy import (
    AdmissionDecision,
    AdmissionGate,
    PolicyDecision,
    SelectionPolicy,
)
from fangbridge.capability.registry import (
    CardRegistry,
    Scarto,
    build_registry,
)

__all__ = [
    "AdmissionDecision",
    "AdmissionGate",
    "CapabilityCard",
    "CapabilityIndex",
    "CardKind",
    "CardRegistry",
    "CardValidationError",
    "DataClass",
    "DiscoveryResult",
    "Evidence",
    "IoSchema",
    "PolicyDecision",
    "PolicyHint",
    "RiskClass",
    "Scarto",
    "ScopeLevel",
    "SelectionPolicy",
    "Trigger",
    "build_registry",
    "discovery_pipeline",
    "validate_card",
]
