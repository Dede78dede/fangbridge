"""FreePool — selezione/fallback intra-pool con quota, breaker, outcome (§5.5).

Mai fallback a pagamento: se nessun provider free è eleggibile, NoFreeProvider.
Ogni tentativo = una riga ledger (outcome iniziale `unknown`); il caller chiama
`record_outcome` appena sa se la risposta è servita.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from fangbridge.free_pool.ledger import BREAKER_402, BREAKER_429, Ledger
from fangbridge.free_pool.router import ProviderHealth, rank_providers
from fangbridge.free_pool.sanitize import sanitize_messages
from fangbridge.free_pool.types import (
    Alias,
    ChatRequest,
    ChatResult,
    DataClass,
    NoFreeProvider,
    Outcome,
    Provider,
    ProviderTimeout,
    ProviderTransportError,
)
from fangbridge.utils import fang_log

# Transport: (provider, messages, max_tokens, timeout_s) -> (status|None, payload)
Transport = Callable[[Provider, tuple[dict[str, str], ...], int, float], tuple[int | None, dict[str, Any]]]

_KIND_COOLDOWN: dict[int, tuple[str, int]] = {
    401: ("auth", BREAKER_429),
    403: ("auth", BREAKER_429),
    429: ("rate_limited", BREAKER_429),
    402: ("payment_required", BREAKER_402),
    410: ("gone", BREAKER_402),
}

# Rango di sensibilità: public < internal < secret (mai comparare i valori str).
_RANK: dict[DataClass, int] = {DataClass.PUBLIC: 0, DataClass.INTERNAL: 1, DataClass.SECRET: 2}

# Fase 51: alias nome richiesto (config/codice) -> nome reale nella fonte segreti.
# Cloudflare: il repo chiede CLOUDFLARE_API_TOKEN (convenzione Workers AI),
# la fonte unificata espone CLOUDFLARE_API_KEY. Mai valori, solo nomi.
ENV_ALIASES: dict[str, str] = {"CLOUDFLARE_API_TOKEN": "CLOUDFLARE_API_KEY"}

# User-Agent del trasporto: l'UA di default di urllib (Python-urllib/...) viene
# respinto da Cloudflare (error 1010) su Groq/OpenRouter/Context7. curl/8.5.0 è
# un UA CLI standard accettato (verificato Fase 51), non una falsa identità browser.
_USER_AGENT = "curl/8.5.0"


class FreePool:
    """Alias -> provider free ordinati; selezione per quota/breaker/classe dati."""

    def __init__(self, aliases: dict[Alias, tuple[str, ...]],
                 providers: dict[str, Provider],
                 ledger: Ledger | None = None,
                 transport: Transport | None = None,
                 clock: Callable[[], float] = time.time,
                 enabled: bool = True, scored_order: bool = False) -> None:
        self.aliases = aliases
        self.providers = providers
        self.ledger = ledger if ledger is not None else Ledger()
        self.transport = transport if transport is not None else self._http
        self._clock = clock
        self.enabled = enabled
        self.scored_order = scored_order  # Fase64 shadow opt-in, default config order
        # Contatori in-memory per le ragioni di non-selezione (tassonomia §5.6).
        self._skipped_breaker = 0
        self._skipped_quota = 0

    # ── selezione ──
    def _eligible(self, alias: Alias, dc: DataClass) -> list[Provider]:
        out: list[Provider] = []
        for name in self.aliases.get(alias, ()):
            p = self.providers.get(name)
            if p is None or not p.free:
                continue
            if _RANK[dc] > _RANK[p.max_data_class]:
                # provider non ammette questa classe dati (es. internal verso public-only).
                continue
            if self.ledger.breaker_open(p.name):
                self._skipped_breaker += 1
                continue
            if not self._quota_ok(p):
                self._skipped_quota += 1
                continue
            out.append(p)
        if self.scored_order and out:
            health = {}
            for k, v in self.ledger.provider_health().items():
                def _i(field: str, v: dict[str, object] = v) -> int:
                    try: return int(str(v.get(field) or 0))
                    except ValueError: return 0
                def _f(field: str, v: dict[str, object] = v) -> float | None:
                    raw = v.get(field)
                    return float(raw) if isinstance(raw, (int, float)) else None
                health[k] = ProviderHealth(
                    provider=str(v.get("provider") or k), calls=_i("calls"),
                    success=_i("success"), quality_fail=_i("quality_fail"),
                    errors=_i("errors"), latency_p50_ms=_f("latency_p50_ms"),
                    latency_p95_ms=_f("latency_p95_ms"), tokens=_i("tokens"))
            out = [s.provider for s in rank_providers(out, health)]
        return out

    def _quota_ok(self, p: Provider) -> bool:
        q = p.quota
        rpm, tpm = self.ledger.window(p.name, 60)
        rpd, tpd = self.ledger.window(p.name, 86400)
        monthly, _ = self.ledger.window(p.name, 30 * 86400)
        token_exhausted = (
            (q.rpm is not None and rpm >= q.rpm)
            or (q.rpd is not None and rpd >= q.rpd)
            or (q.tpm is not None and tpm >= q.tpm)
            or (q.tpd is not None and tpd >= q.tpd)
            or (q.monthly_calls is not None and monthly >= q.monthly_calls)
        )
        # Cloudflare Workers AI: quota Neurons/giorno (misurati quando esposti).
        neurons_exhausted = (
            q.neurons_daily is not None
            and self.ledger.neurons_window(p.name, 86400) >= q.neurons_daily
        )
        return not (token_exhausted or neurons_exhausted)

    # ── chat ──
    def chat(self, req: ChatRequest) -> ChatResult:  # noqa: C901 — multi-step da contratto §5.5
        if not self.enabled:
            raise NoFreeProvider("pool disabilitato (enabled=false)")
        if req.data_class is DataClass.SECRET:
            self.ledger.record(
                provider="", model="", alias=req.alias.value,
                data_class=DataClass.PUBLIC.value, status=None,
                error_kind="secret_blocked")
            fang_log.emit(fang_log.build_record(
                "WARNING", "secret_blocked", "free_pool", fields={
                    "alias": req.alias.value, "purpose": req.purpose}))
            raise ValueError("data_class=SECRET non lascia mai il PC")

        messages = req.messages
        if req.data_class is DataClass.INTERNAL:
            messages, blocked = sanitize_messages(req.messages)
            if blocked:
                fang_log.emit(fang_log.build_record(
                    "WARNING", "sanitize_blocked", "free_pool", fields={
                        "alias": req.alias.value, "purpose": req.purpose}))
                raise NoFreeProvider(
                    f"sanitize_blocked: marcatori sospetti residui per alias={req.alias.value}")

        candidates = self._eligible(req.alias, req.data_class)
        if not candidates:
            raise NoFreeProvider(
                f"no free provider eligible for alias={req.alias.value} "
                f"class={req.data_class.value}")

        last_error: BaseException | None = None
        for p in candidates:
            retried = False
            while True:
                t0 = self._clock()
                try:
                    status, payload = self.transport(p, messages, req.max_tokens, p.timeout_s)
                except ProviderTimeout:
                    latency = int((self._clock() - t0) * 1000)
                    self.ledger.record(p.name, p.model, req.alias.value,
                                       req.data_class.value, status=None,
                                       latency_ms=latency, error_kind="timeout")
                    if not retried:
                        retried = True
                        continue
                    last_error = ProviderTimeout(f"{p.name} timeout")
                    break
                except ProviderTransportError as e:
                    latency = int((self._clock() - t0) * 1000)
                    self.ledger.record(p.name, p.model, req.alias.value,
                                       req.data_class.value, status=None,
                                       latency_ms=latency, error_kind="transport")
                    last_error = e
                    break

                usage = payload.get("usage", {}) if isinstance(payload, dict) else {}
                tokens_in = usage.get("prompt_tokens")
                tokens_out = usage.get("completion_tokens")
                neurons = _extract_neurons(payload)
                latency = int((self._clock() - t0) * 1000)
                call_id = self.ledger.record(
                    p.name, p.model, req.alias.value, req.data_class.value,
                    tokens_in=_to_int(tokens_in), tokens_out=_to_int(tokens_out),
                    neurons=neurons, status=status, latency_ms=latency)

                if status == 200:
                    text = ""
                    try:
                        text = payload["choices"][0]["message"]["content"]
                    except (KeyError, IndexError, TypeError):
                        text = ""
                    return ChatResult(p.name, p.model, text,
                                      _to_int(tokens_in), _to_int(tokens_out),
                                      latency, call_id)

                if status is None:
                    self.ledger.set_outcome(call_id, Outcome.FAILURE_ERROR.value)
                    last_error = ProviderTransportError(f"{p.name} nessuno status HTTP")
                    break

                kind_cooldown = _KIND_COOLDOWN.get(status)
                if kind_cooldown is not None:
                    kind, cooldown = kind_cooldown
                    self.ledger.set_outcome(call_id, Outcome.FAILURE_ERROR.value)
                    self.ledger.open_breaker(p.name, cooldown)
                    last_error = RuntimeError(f"{p.name} HTTP {status}")
                    break
                if status == 400:
                    self.ledger.set_outcome(call_id, Outcome.FAILURE_ERROR.value)
                    last_error = RuntimeError(f"{p.name} HTTP 400 bad request")
                    break
                if 500 <= status <= 599:
                    self.ledger.set_outcome(call_id, Outcome.FAILURE_ERROR.value)
                    if not retried:
                        retried = True
                        continue
                    last_error = RuntimeError(f"{p.name} HTTP {status}")
                    break
                # Status imprevisto: tratta come errore, passa al successivo.
                last_error = RuntimeError(f"{p.name} HTTP {status}")
                break

        raise NoFreeProvider(f"all free providers failed for {req.alias.value}: {last_error}")

    def record_outcome(self, call_id: int, outcome: Outcome) -> None:
        self.ledger.set_outcome(call_id, outcome.value)

    def stats(self, since_days: int = 14) -> dict[str, object]:
        return {
            "ledger": self.ledger.stats(since_days),
            "skipped_breaker": self._skipped_breaker,
            "skipped_quota": self._skipped_quota,
        }

    # ── trasporto HTTP di default (OpenAI-compatibile) ──
    @staticmethod
    def _http(p: Provider, messages: tuple[dict[str, str], ...],
              max_tokens: int, timeout_s: float) -> tuple[int | None, dict[str, Any]]:
        payload: dict[str, Any] = {"model": p.model, "messages": list(messages),
                                   "max_tokens": max_tokens}
        if p.data_collection:
            payload["provider"] = {"data_collection": p.data_collection}
        body = json.dumps(payload).encode()
        headers = {"Content-Type": "application/json", "User-Agent": _USER_AGENT}
        key = _env_value(p.api_key_env)
        if key:
            headers["Authorization"] = "Bearer " + key
        url = _resolve_base_url(p).rstrip("/") + "/chat/completions"
        req = urllib.request.Request(url, data=body, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as r:
                return int(r.status), json.loads(r.read())
        except urllib.error.HTTPError as e:
            return int(e.code), {}
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if isinstance(e, TimeoutError) or "timed out" in str(e).lower():
                raise ProviderTimeout(str(e)) from e
            raise ProviderTransportError(str(e)) from e


def _env_value(name: str | None) -> str | None:
    """Valore env per `name`, risolvendo l'alias (es. TOKEN -> KEY). Mai logga."""
    if not name:
        return None
    for candidate in (name, ENV_ALIASES.get(name)):
        if candidate:
            value = os.environ.get(candidate)
            if value:
                return value
    return None


def _resolve_base_url(p: Provider) -> str:
    """Risolve i placeholder del base_url (es. Cloudflare {ACCOUNT_ID})."""
    url = p.base_url
    if "{ACCOUNT_ID}" in url:
        acct = os.environ.get("CLOUDFLARE_ACCOUNT_ID") or ""
        if not acct:
            raise ProviderTransportError(
                f"{p.name}: base_url contiene {{ACCOUNT_ID}} ma "
                "CLOUDFLARE_ACCOUNT_ID è assente")
        url = url.replace("{ACCOUNT_ID}", acct)
    return url


def _extract_neurons(payload: dict[str, Any] | None) -> float | None:
    """Neurons Cloudflare consumati, se esposti; None altrimenti (stima dichiarata).

    Workers AI espone i Neurons nel campo ``usage.neurons`` (endpoint OpenAI
    compatibile) o ``usage.neuron_count`` (formato nativo). Se assente non
    inventiamo nulla: None e la quota Neurons è applicata per tetto dichiarato.
    """
    if not isinstance(payload, dict):
        return None
    usage = payload.get("usage")
    result = payload.get("result")
    candidates: list[object] = [payload.get("neurons")]
    if isinstance(usage, dict):
        candidates.extend((usage.get("neurons"), usage.get("neuron_count")))
    if isinstance(result, dict):
        candidates.append(result.get("neurons"))
        rusage = result.get("usage")
        if isinstance(rusage, dict):
            candidates.extend((rusage.get("neurons"), rusage.get("neuron_count")))
    for candidate in candidates:
        if isinstance(candidate, (int, float)) and not isinstance(candidate, bool):
            return float(candidate)
    return None


def _to_int(v: object) -> int | None:
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float, str)):
        try:
            return int(v)
        except (TypeError, ValueError):
            return None
    return None
