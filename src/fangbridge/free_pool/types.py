"""Tipi fondamentali e DTO del free-pool (contratti report 77 §5.1/§5.2/§5.5).

Fonte di verità: specifiche 77 §5. Tipi frozen/slots, StrEnum serializzabile,
Protocol per l'interfaccia. Nessuna dipendenza oltre la stdlib.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol


class DataClass(StrEnum):
    PUBLIC = "public"      # può uscire verso qualsiasi provider free
    INTERNAL = "internal"  # solo provider con privacy verificata, dopo sanitizzazione
    SECRET = "secret"      # mai esce dal PC; selezione provider = errore


class Outcome(StrEnum):
    SUCCESS = "success"            # risposta utile, accettata dal caller
    SUCCESS_UNUSED = "unused"      # risposta ok ma non usata
    FAILURE_QUALITY = "quality"    # risposta scadente/errata
    FAILURE_ERROR = "error"        # errore tecnico (rete, 5xx, timeout)
    SKIPPED_NO_FREE = "skipped"    # nessun provider free eleggibile: salto + log
    UNKNOWN = "unknown"            # outcome non ancora registrato


class Alias(StrEnum):
    MAINTENANCE = "maintenance"
    GUARD = "guard"
    PUBLIC_SECOND_OPINION = "public-second-opinion"
    PUBLIC_NIGHT_SLOW = "public-night-slow"
    CODE_PUBLIC_FAST = "code-public-fast"
    REVIEW_PUBLIC = "review-public"
    VISION_PUBLIC = "vision-public"
    EMERGENCY_PUBLIC = "emergency-public"
    SHADOW_PUBLIC_EVAL = "shadow-public-eval"


class ConfigError(RuntimeError):
    """Configurazione non valida: il pool non parte (fail-closed §5.4)."""


@dataclass(frozen=True, slots=True)
class Quota:
    """Limiti free dichiarati; None = non dichiarato/ignoto. Sempre con data verifica."""
    rpm: int | None = None
    rpd: int | None = None
    tpm: int | None = None
    tpd: int | None = None
    monthly_calls: int | None = None
    neurons_daily: float | None = None  # Cloudflare Workers AI: Neurons/giorno free (Fase 51)
    verified_on: str = ""          # ISO date, obbligatoria se un limite è valorizzato


@dataclass(frozen=True, slots=True)
class Provider:
    name: str                      # es. "groq", "ovh-anon", "cloudflare"
    model: str
    base_url: str                  # endpoint OpenAI-compatibile
    api_key_env: str | None        # NOME variabile, mai valore; None = anonimo
    free: bool                     # False => mai selezionato dal pool (invariante §2.1)
    max_data_class: DataClass      # classe massima ammessa verso questo provider
    quota: Quota = field(default_factory=Quota)
    timeout_s: float = 30.0
    max_context_tokens: int | None = None  # es. Groq free: contesto operativo ≤6–7K
    data_collection: str | None = None  # OpenRouter: "deny" esclude provider che raccolgono dati
    chat_path: str = "/chat/completions"  # Pollinations Classic usa /openai


@dataclass(frozen=True, slots=True)
class ChatRequest:
    alias: Alias
    messages: tuple[dict[str, str], ...]
    data_class: DataClass = DataClass.PUBLIC
    max_tokens: int = 512
    purpose: str = ""              # etichetta breve per ledger/log, senza contenuti


@dataclass(frozen=True, slots=True)
class ChatResult:
    provider: str
    model: str
    text: str
    tokens_in: int | None
    tokens_out: int | None
    latency_ms: int
    call_id: int                   # riga ledger, per registrare outcome dopo


class NoFreeProvider(RuntimeError):  # noqa: N818 — nome da contratto §5.5
    """Nessun provider free eleggibile. Il caller salta e logga; mai fallback paid."""


class ProviderTimeout(RuntimeError):  # noqa: N818 — nome di dominio (error_kind=timeout)
    """Timeout di rete verso un provider (nessuno status HTTP)."""


class ProviderTransportError(RuntimeError):
    """Errore di trasporto generico verso un provider (nessuno status HTTP)."""


class FreePool(Protocol):
    def chat(self, req: ChatRequest) -> ChatResult: ...
    def record_outcome(self, call_id: int, outcome: Outcome) -> None: ...
    def stats(self, since_days: int = 14) -> dict[str, object]: ...


_API_KEY_ENV_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def validate_provider(p: Provider) -> None:
    if p.data_collection not in (None, "allow", "deny"):
        raise ConfigError(f"provider {p.name}: data_collection deve essere allow|deny")
    """Invarianti §5.2. Solleva ConfigError se violate."""
    if p.max_data_class is DataClass.SECRET:
        raise ConfigError(f"provider {p.name}: max_data_class=secret vietato per provider remoto")
    if p.api_key_env is not None and not _API_KEY_ENV_RE.match(p.api_key_env):
        raise ConfigError(
            f"provider {p.name}: api_key_env deve essere un nome env valido, "
            f"ricevuto {p.api_key_env!r}")
    if any(v is not None for v in (
            p.quota.rpm, p.quota.rpd, p.quota.tpm, p.quota.tpd,
            p.quota.monthly_calls, p.quota.neurons_daily)) \
            and not p.quota.verified_on:
        # warning (non blocco) — il chiamante logga; qui non facciamo nulla.
        pass
