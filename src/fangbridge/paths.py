"""Risoluzione root FangBridge: package core + deployment personale.

Precedenza dichiarata: FANGBRIDGE_ROOT esplicita, checkout repo che
contiene questo package (config/tool-catalog.json presente), default
personale ~/.deepseek. Nessuna scrittura, nessuna rete.
"""
from __future__ import annotations

import os
from pathlib import Path


def fangbridge_root(env: dict[str, str] | None = None) -> Path:
    environ = os.environ if env is None else env
    explicit = environ.get("FANGBRIDGE_ROOT", "").strip()
    if explicit:
        return Path(explicit).expanduser()
    checkout = Path(__file__).resolve().parents[2]
    if (checkout / "config" / "tool-catalog.json").exists():
        return checkout
    return Path.home() / ".deepseek"
