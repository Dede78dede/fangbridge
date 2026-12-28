"""Free-pool FangBridge (Fase 50) — quota ledger, breaker, outcome (§5).

Pool off di default (config `enabled=false`). Contratti tipizzati: DataClass/
Outcome/Alias StrEnum, Provider/Quota dataclass frozen, FreePool Protocol,
errori dominio tipizzati. stdlib only.
"""
from __future__ import annotations

from fangbridge.free_pool.config import DEFAULT_CONFIG_PATH, PoolConfig, load_config
from fangbridge.free_pool.ledger import Ledger
from fangbridge.free_pool.pool import FreePool
from fangbridge.free_pool.sanitize import has_suspicious_markers, sanitize_internal
from fangbridge.free_pool.types import (
    Alias,
    ChatRequest,
    ChatResult,
    ConfigError,
    DataClass,
    NoFreeProvider,
    Outcome,
    Provider,
    ProviderTimeout,
    ProviderTransportError,
    Quota,
    validate_provider,
)

__all__ = [
    "Alias",
    "ChatRequest",
    "ChatResult",
    "ConfigError",
    "DataClass",
    "DEFAULT_CONFIG_PATH",
    "FreePool",
    "Ledger",
    "NoFreeProvider",
    "Outcome",
    "PoolConfig",
    "Provider",
    "ProviderTimeout",
    "ProviderTransportError",
    "Quota",
    "has_suspicious_markers",
    "load_config",
    "sanitize_internal",
    "validate_provider",
]
