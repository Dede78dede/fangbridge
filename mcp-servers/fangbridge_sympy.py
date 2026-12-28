#!/usr/bin/env python3
"""FangBridge SymPy ristretto + Kaprekar — profilo matematica opt-in (Fase 32).

Sostituisce la versione precedente che usava ``sympify`` su input libero
(= eval: verificato 2026-12-21, ``__import__`` eseguito). Ora:

- parser AST in allowlist condiviso (``fang_math_parser``), mai
  ``sympify``/``parse_expr``/``eval`` su input del modello;
- tool tipizzati con limiti (lunghezza/nodi/esponenti/output), timeout
  SIGALRM e tetto memoria RLIMIT_AS impostato in ``main()``;
- ogni risultato porta ``epistemic_status`` e dominio/assunzioni;
- Kaprekar in aritmetica esatta pura (niente import SymPy: avvio rapido),
  classificazione esaustiva con memoizzazione sul grafo funzionale;
- SymPy importato lazy solo per i tool simbolici; se assente, errore
  tipizzato ``backend_unavailable`` e i tool Kaprekar restano attivi.
- Nessuna rete, nessun file, nessun segreto (env vuota nel profilo).

Tool: kaprekar_step, kaprekar_orbit, kaprekar_classify, sympy_simplify,
sympy_factor, sympy_expand, sympy_solve, sympy_verify (nomi storici
conservati; dominio opzionale generic|real|positive|integer).
Rollback: rimozione dal profilo matematica (docs/53-fase32-*.md).
"""
from __future__ import annotations

import json
import os
import signal
import sys
import time
from collections import Counter
from contextlib import contextmanager

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fang_math_parser import Rejected, convert, parse_expression  # noqa: E402

TIMEOUT_S = 5
CLASSIFY_TIMEOUT_S = 15
MAX_OUTPUT_CHARS = 10000
MEMORY_LIMIT_MB = 512
DOMAINS = ("generic", "real", "positive", "integer")


@contextmanager
def time_limit(seconds: int = TIMEOUT_S):
    def handler(signum, frame):  # noqa: ARG001
        raise TimeoutError(f"computation exceeded {seconds}s (inconclusive)")

    old = signal.signal(signal.SIGALRM, handler)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


def _bounded(text: str) -> str:
    if len(text) > MAX_OUTPUT_CHARS:
        raise Rejected("output too large")
    return text


# ---------------------------------------------------------------- Kaprekar
def _check_width(value: object, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise Rejected("width must be an integer")
    if not lo <= value <= hi:
        raise Rejected(f"width must be {lo}..{hi}")
    return value


def _check_value(value: object, width: int) -> int:
    raw = str(value).strip()
    if not raw.isdigit() or len(raw) > width:
        raise Rejected("value must be digits fitting width (leading zeros kept)")
    return int(raw)


def kaprekar_step(value: int, width: int) -> int:
    digits = f"{value:0{width}d}"
    return int("".join(sorted(digits, reverse=True))) - int("".join(sorted(digits)))


def tool_kaprekar_step(args: dict) -> dict:
    width = _check_width(args.get("width", 4), 2, 12)
    value = _check_value(args["value"], width)
    digits = f"{value:0{width}d}"
    desc = "".join(sorted(digits, reverse=True))
    asc = "".join(sorted(digits))
    return {
        "width": width,
        "value": digits,
        "descending": desc,
        "ascending": asc,
        "result": f"{int(desc) - int(asc):0{width}d}",
        "epistemic_status": "demonstrated_by_finite_computation",
    }


def tool_kaprekar_orbit(args: dict) -> dict:
    width = _check_width(args.get("width", 4), 2, 8)
    value = _check_value(args["value"], width)
    orbit, seen = [value], {value: 0}
    for _ in range(1000):
        nxt = kaprekar_step(orbit[-1], width)
        if nxt in seen:
            cycle = orbit[seen[nxt] :]
            kind = (
                "fixed_point"
                if len(cycle) == 1 and kaprekar_step(cycle[0], width) == cycle[0]
                else "cycle"
            )
            return {
                "width": width,
                "start": f"{value:0{width}d}",
                "orbit": [f"{v:0{width}d}" for v in orbit],
                "attractor": [f"{v:0{width}d}" for v in cycle],
                "attractor_kind": kind,
                "steps_to_attractor": seen[nxt],
                "epistemic_status": "demonstrated_by_finite_computation",
            }
        seen[nxt] = len(orbit)
        orbit.append(nxt)
    raise Rejected("orbit did not close within 1000 steps")


def tool_kaprekar_classify(args: dict) -> dict:
    """Exhaustive attractor/basin classification, memoised functional graph.

    Each state is resolved once (attractor id + distance), so width 5
    (100k starts) stays O(N) steps instead of one full orbit per start.
    """
    width = _check_width(args.get("width", 4), 2, 5)
    total = 10**width
    resolved: dict[int, tuple[tuple[int, ...], int]] = {}  # value -> (cycle, dist)
    basins: Counter = Counter()
    max_steps = 0
    with time_limit(CLASSIFY_TIMEOUT_S):
        for start in range(total):
            if start in resolved:
                cycle, dist = resolved[start]
            else:
                path, index, value = [], {}, start
                while value not in resolved and value not in index:
                    index[value] = len(path)
                    path.append(value)
                    value = kaprekar_step(value, width)
                if value in index:  # cycle inside this path
                    cycle = tuple(sorted(path[index[value] :]))
                    tail = path[: index[value]]
                    for node in path[index[value] :]:
                        resolved[node] = (cycle, 0)
                else:  # reached a previously resolved state
                    cycle, base_dist = resolved[value]
                    tail = path
                    for offset, node in enumerate(reversed(tail), start=1):
                        resolved[node] = (cycle, base_dist + offset)
                    tail = []
                for offset, node in enumerate(reversed(tail), start=1):
                    resolved[node] = (cycle, offset)
                cycle, dist = resolved[start]
            basins[cycle] += 1
            max_steps = max(max_steps, dist)
    return {
        "width": width,
        "total_starts": total,
        "attractors": [
            {"values": [f"{v:0{width}d}" for v in cycle], "basin_size": n}
            for cycle, n in basins.most_common()
        ],
        "max_steps_to_attractor": max_steps,
        "epistemic_status": "demonstrated_by_exhaustive_enumeration",
    }


# ------------------------------------------------------------------ SymPy
def _sympy():
    try:
        import sympy as sp
    except ImportError as exc:
        raise Rejected(
            "backend_unavailable: sympy not importable by this interpreter"
        ) from exc
    return sp


def _domain(args: dict) -> str:
    domain = args.get("domain", "generic")
    if domain not in DOMAINS:
        raise Rejected(f"domain must be one of {DOMAINS}")
    return domain


class _SympyBackend:
    def __init__(self, sp, domain: str):
        self.sp = sp
        assumptions = {
            "generic": {},
            "real": {"real": True},
            "positive": {"positive": True},
            "integer": {"integer": True},
        }[domain]
        self.symbols = {
            name: sp.Symbol(name, **assumptions)
            for name in ("x", "y", "z", "n", "t", "k")
        }
        self.constants = {"pi": sp.pi, "E": sp.E, "phi": sp.GoldenRatio, "I": sp.I}
        self.functions = {
            "sqrt": sp.sqrt,
            "Abs": sp.Abs,
            "sin": sp.sin,
            "cos": sp.cos,
            "exp": sp.exp,
            "log": sp.log,
            "factorial": sp.factorial,
        }

    def number(self, value):
        sp = self.sp
        return sp.Integer(value) if isinstance(value, int) else sp.Float(value)

    def symbol(self, name):
        return self.symbols[name]

    def constant(self, name):
        return self.constants[name]

    def call(self, name, arg):
        return self.functions[name](arg)

    def binop(self, op, left, right):
        sp = self.sp
        return {
            "add": lambda: left + right,
            "sub": lambda: left - right,
            "mul": lambda: left * right,
            "div": lambda: left / right,
            "pow": lambda: sp.Pow(left, right),
            "mod": lambda: sp.Mod(left, right),
        }[op]()


def _parse(args: dict, key: str, domain: str):
    sp = _sympy()
    return sp, convert(parse_expression(args[key]), _SympyBackend(sp, domain))


def tool_sympy_simplify(args: dict) -> dict:
    domain = _domain(args)
    sp, expr = _parse(args, "expr", domain)
    with time_limit():
        result = sp.simplify(expr)
        factored = sp.factor(result)
    return {
        "input": args["expr"],
        "simplified": _bounded(str(result)),
        "factored": _bounded(str(factored)),
        "latex": _bounded(sp.latex(result)),
        "domain": domain,
        "assumptions": "none (generic complex symbols)" if domain == "generic" else domain,
        "epistemic_status": "derived_symbolic",
    }


def tool_sympy_factor(args: dict) -> dict:
    domain = _domain(args)
    sp, expr = _parse(args, "expr", domain)
    with time_limit():
        result = sp.factor(expr)
    return {
        "input": args["expr"],
        "result": _bounded(str(result)),
        "domain": domain,
        "epistemic_status": "derived_symbolic",
    }


def tool_sympy_expand(args: dict) -> dict:
    domain = _domain(args)
    sp, expr = _parse(args, "expr", domain)
    with time_limit():
        result = sp.expand(expr)
    return {
        "input": args["expr"],
        "result": _bounded(str(result)),
        "domain": domain,
        "epistemic_status": "derived_symbolic",
    }


def tool_sympy_solve(args: dict) -> dict:
    domain = _domain(args)
    sp = _sympy()
    backend = _SympyBackend(sp, domain)
    equation = str(args["equation"])
    if equation.count("=") > 1:
        raise Rejected("equation must contain at most one '='")
    if "=" in equation:
        left, right = equation.split("=", 1)
        eq = sp.Eq(
            convert(parse_expression(left.strip()), backend),
            convert(parse_expression(right.strip()), backend),
        )
    else:
        eq = sp.Eq(convert(parse_expression(equation), backend), 0)
    symbol_name = args.get("symbol", "x")
    if symbol_name not in backend.symbols:
        raise Rejected("symbol must be one of x y z n t k")
    with time_limit():
        sols = sp.solve(eq, backend.symbols[symbol_name], dict=False)
    if not isinstance(sols, list):
        sols = [sols]
    return {
        "input": equation,
        "symbol": symbol_name,
        "solutions": [_bounded(str(s)) for s in sols[:50]],
        "domain": domain,
        "completeness": "solutions returned by sympy.solve; completeness not "
        "certified for transcendental/parametric cases",
        "epistemic_status": "derived_symbolic",
    }


def tool_sympy_verify(args: dict) -> dict:
    domain = _domain(args)
    sp = _sympy()
    backend = _SympyBackend(sp, domain)
    lhs = convert(parse_expression(args["expr1"]), backend)
    rhs = convert(parse_expression(args["expr2"]), backend)
    with time_limit():
        diff = sp.simplify(lhs - rhs)
    proven = diff == 0
    return {
        "expr1": args["expr1"],
        "expr2": args["expr2"],
        "difference_simplified": _bounded(str(diff)),
        "verdict": "identity_proven_by_simplification" if proven else "not_proven",
        "note": "not_proven does not mean false; try a domain, a Z3 "
        "counterexample (fangbridge-z3) or Lean",
        "domain": domain,
        "epistemic_status": "derived_symbolic" if proven else "unresolved",
    }


# -------------------------------------------------------------------- MCP
_STR = {"type": "string"}
_DOMAIN_PROP = {"type": "string", "enum": list(DOMAINS), "default": "generic"}
TOOLS = {
    "kaprekar_step": (
        tool_kaprekar_step,
        "One Kaprekar step with descending/ascending decomposition (width 2..12)",
        {"value": _STR, "width": {"type": "integer", "default": 4}},
        ["value"],
    ),
    "kaprekar_orbit": (
        tool_kaprekar_orbit,
        "Orbit and attractor of one Kaprekar start (width 2..8)",
        {"value": _STR, "width": {"type": "integer", "default": 4}},
        ["value"],
    ),
    "kaprekar_classify": (
        tool_kaprekar_classify,
        "Exhaustive attractor/basin classification (width 2..5, memoised)",
        {"width": {"type": "integer", "default": 4}},
        [],
    ),
    "sympy_simplify": (
        tool_sympy_simplify,
        "Simplify+factor an allowlisted expression in x,y,z,n,t,k (no sympify)",
        {"expr": _STR, "domain": _DOMAIN_PROP},
        ["expr"],
    ),
    "sympy_factor": (
        tool_sympy_factor,
        "Factor an allowlisted expression",
        {"expr": _STR, "domain": _DOMAIN_PROP},
        ["expr"],
    ),
    "sympy_expand": (
        tool_sympy_expand,
        "Expand an allowlisted expression",
        {"expr": _STR, "domain": _DOMAIN_PROP},
        ["expr"],
    ),
    "sympy_solve": (
        tool_sympy_solve,
        "Solve an allowlisted equation for one symbol (completeness declared)",
        {"equation": _STR, "symbol": _STR, "domain": _DOMAIN_PROP},
        ["equation"],
    ),
    "sympy_verify": (
        tool_sympy_verify,
        "Check expr1-expr2 simplifies to 0; not_proven != false (try Z3)",
        {"expr1": _STR, "expr2": _STR, "domain": _DOMAIN_PROP},
        ["expr1", "expr2"],
    ),
}


def handle(req: dict) -> dict | None:
    method, rid = req.get("method", ""), req.get("id", 1)
    if method.startswith("notifications/"):
        return None
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": name,
                        "description": desc,
                        "inputSchema": {
                            "type": "object",
                            "properties": props,
                            "required": required,
                        },
                    }
                    for name, (_, desc, props, required) in TOOLS.items()
                ]
            },
        }
    if method == "tools/call":
        params = req.get("params") or {}
        name = params.get("name", "")
        started = time.monotonic()
        try:
            if name not in TOOLS:
                raise Rejected(f"unknown tool: {name}")
            out = TOOLS[name][0](params.get("arguments") or {})
            out["elapsed_ms"] = round((time.monotonic() - started) * 1000, 1)
            result = {
                "content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}],
                "structuredContent": out,
                "isError": False,
            }
        except (Rejected, TimeoutError, KeyError, TypeError, ValueError) as exc:
            result = {
                "content": [{"type": "text", "text": f"rejected: {exc}"}],
                "isError": True,
            }
        return {"jsonrpc": "2.0", "id": rid, "result": result}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Unknown"}}


def main() -> None:
    try:
        import resource

        limit = MEMORY_LIMIT_MB * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    except (ImportError, ValueError, OSError):
        pass  # timeout + input bounds remain the hard controls
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle, name="fangbridge-sympy", version="2.0.0")


if __name__ == "__main__":
    main()
