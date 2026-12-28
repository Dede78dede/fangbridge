#!/usr/bin/env python3
"""Shim compatibilita deployment personale/CodeWhale (P2 Fase146).

La tassonomia canonica vive in src/fangbridge/intent_catalog.py ed e
inclusa nella wheel. Hook e meta-router repo-local continuano a usare
`from intent_catalog import ...` senza duplicare categorie/scoring.
"""
import importlib.util as _ilu
from pathlib import Path as _Path

_spec = _ilu.spec_from_file_location(
    "fangbridge_intent_catalog_canonical",
    _Path(__file__).resolve().parents[1] / "src" / "fangbridge" / "intent_catalog.py")
if _spec is None or _spec.loader is None:
    raise ImportError("intent catalog canonico assente")
_mod = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
globals().update({k: getattr(_mod, k) for k in dir(_mod) if not k.startswith("__")})
