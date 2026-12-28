#!/usr/bin/env python3
"""FangBridge ottimizzazione discreta — profilo matematica opt-in (Fase 42).

Backend CP-SAT (OR-Tools) **assente** su local-host e non installato in
questa fase: wheel cp314 9.15.6755 ~29,8 MB + pandas/numpy/protobuf/
absl su RAM 3,4 GiB/swap quasi pieno (precedenti Fasi 34/38/39).
Extra opt-in ``ortools`` in pyproject per installazione futura
consapevole. Nel frattempo il tool risolve davvero con branch-and-
bound stdlib esatto (schema tipizzato ristretto: selezione binaria
sotto capacita', niente modelli/codice arbitrari) dichiarando sempre
backend, status, bound e gap: ``optimal`` solo con prova, timeout
mai spacciato per ottimo. ``solver=cpsat`` senza backend risponde
``backend_unavailable`` tipizzato.

Tool: ortools_status, discrete_optimize.
Rollback: rimozione dal profilo matematica (docs/62).
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from fangbridge.utils import discrete_opt  # noqa: E402


def tool_status(_args: dict) -> dict:
    return discrete_opt.status()


def tool_optimize(args: dict) -> dict:
    try:
        return discrete_opt.optimize(
            args.get("items"), args.get("capacity"),
            timeout_s=args.get("timeout_s", 5.0),
            solver=args.get("solver", "auto"))
    except ValueError as exc:
        return {"error": "invalid_input", "detail": str(exc),
                "epistemic_status": "no_result_produced"}


TOOLS = [
    ("ortools_status",
     "Stato backend ottimizzazione discreta: stdlib B&B sempre, "
     "CP-SAT opt-in (assente su local-host Fase42). Read-only.",
     {}, []),
    ("discrete_optimize",
     "Selezione binaria ottima sotto capacita' (knapsack tipizzato): "
     "items[{name,weight,value}], capacity, timeout_s, solver "
     "auto|stdlib|cpsat. Dichiara backend/status/bound/gap; optimal "
     "solo con prova, timeout con gap esplicito.",
     {"items": "array", "capacity": "integer",
      "timeout_s": "number", "solver": "string"},
     ["items", "capacity"]),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    args = args or {}
    if name == "ortools_status":
        return tool_status(args)
    if name == "discrete_optimize":
        return tool_optimize(args)
    return {"error": f"tool sconosciuto: {name}"}


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-ortools", "1.0", handler, TOOLS, timeout=60)
