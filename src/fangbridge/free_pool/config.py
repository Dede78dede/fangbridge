"""Loader di configurazione del pool (contratto §5.4) — fail-closed.

Parsing TOML stdlib (tomllib), solo nomi env (mai valori chiave). Il pool non
parte (ConfigError) se: paid_fallback=true, provider sconosciuto in un alias,
max_data_class="secret", api_key_env che sembra un valore/chiave inline.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import tomllib

from fangbridge.free_pool.types import (
    Alias,
    ConfigError,
    DataClass,
    Provider,
    Quota,
    validate_provider,
)

def _default_config_path() -> str:
    env = os.environ.get("FANGBRIDGE_FREE_POOL_CONFIG")
    if env:
        return os.path.expanduser(env)
    repo = Path(__file__).resolve().parents[3] / "config/free-pool.toml"
    if repo.is_file():
        return str(repo)
    return os.path.expanduser("~/.deepseek/config/free-pool.toml")


DEFAULT_CONFIG_PATH = _default_config_path()


@dataclass(frozen=True, slots=True)
class PoolConfig:
    enabled: bool = False
    maintenance_daily_only: bool = True
    paid_fallback: bool = False
    default_data_class: DataClass = DataClass.PUBLIC
    aliases: dict[Alias, tuple[str, ...]] = field(default_factory=dict)
    providers: dict[str, Provider] = field(default_factory=dict)


def load_config(path: str | os.PathLike[str] = DEFAULT_CONFIG_PATH) -> PoolConfig:
    """Carica e valida la config. Solleva ConfigError su qualsiasi violazione."""
    with open(path, "rb") as f:
        raw = tomllib.load(f)

    pool = raw.get("pool", {})
    paid_fallback = bool(pool.get("paid_fallback", False))
    if paid_fallback:
        raise ConfigError("paid_fallback=true è vietato (mai fallback a pagamento)")

    default_dc = DataClass(str(pool.get("default_data_class", "public")))

    # Provider
    providers: dict[str, Provider] = {}
    for name, spec in (raw.get("providers") or {}).items():
        pname = str(name)
        max_dc = DataClass(str(spec.get("max_data_class", "public")))
        q_raw = spec.get("quota", {}) or {}
        quota = Quota(
            rpm=_int_or_none(q_raw.get("rpm")),
            rpd=_int_or_none(q_raw.get("rpd")),
            tpm=_int_or_none(q_raw.get("tpm")),
            tpd=_int_or_none(q_raw.get("tpd")),
            monthly_calls=_int_or_none(q_raw.get("monthly_calls")),
            neurons_daily=_float_or_none(q_raw.get("neurons_daily")),
            verified_on=str(q_raw.get("verified_on", "")),
        )
        api_key_env = spec.get("api_key_env")
        if api_key_env is not None:
            api_key_env = str(api_key_env)
        provider = Provider(
            name=pname,
            model=str(spec.get("model", "")),
            base_url=str(spec.get("base_url", "")),
            api_key_env=api_key_env,
            free=bool(spec.get("free", False)),
            max_data_class=max_dc,
            quota=quota,
            timeout_s=float(spec.get("timeout_s", 30.0)),
            max_context_tokens=_int_or_none(spec.get("max_context_tokens")),
            data_collection=(str(spec["data_collection"]) if spec.get("data_collection") else None),
            chat_path=str(spec.get("chat_path", "/chat/completions")),
        )
        validate_provider(provider)
        providers[pname] = provider

    # Alias — provider sconosciuto = fail-closed
    aliases: dict[Alias, tuple[str, ...]] = {}
    for alias_name, spec in (raw.get("aliases") or {}).items():
        alias = Alias(str(alias_name))
        prov_names = tuple(str(x) for x in (spec.get("providers") or []))
        for pn in prov_names:
            if pn not in providers:
                raise ConfigError(
                    f"alias {alias.value}: provider sconosciuto {pn!r}")
        aliases[alias] = prov_names

    return PoolConfig(
        enabled=bool(pool.get("enabled", False)),
        maintenance_daily_only=bool(pool.get("maintenance_daily_only", True)),
        paid_fallback=paid_fallback,
        default_data_class=default_dc,
        aliases=aliases,
        providers=providers,
    )


def _int_or_none(v: object) -> int | None:
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise ConfigError(f"valore quota non numerico: {v!r}")
    try:
        return int(v)
    except (TypeError, ValueError):
        raise ConfigError(f"valore quota non numerico: {v!r}") from None


def _float_or_none(v: object) -> float | None:
    """Quota frazionaria (Neurons Cloudflare) o None se assente."""
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise ConfigError(f"valore quota non numerico: {v!r}")
    try:
        return float(v)
    except (TypeError, ValueError):
        raise ConfigError(f"valore quota non numerico: {v!r}") from None
