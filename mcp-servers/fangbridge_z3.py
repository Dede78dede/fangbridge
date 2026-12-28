#!/usr/bin/env python3
"""FangBridge Z3 ristretto — controesempi/vincoli, profilo matematica (Fase 32).

Accanto a ``fangbridge-sympy``: SymPy semplifica/prova per semplificazione,
Z3 cerca controesempi o modelli SMT. Stesso parser AST in allowlist
(``fang_math_parser``), mai eval/sympify. Z3 importato lazy: se assente
nell'interprete, errore tipizzato ``backend_unavailable`` (su local-host il
profilo matematica lo lancia col venv esistente ``~/kaprekar1/.venv``,
z3-solver 5.3.2.0, nessun download in Fase 32).

Limiti: solver timeout 5 s, vincoli <=20, bound di default [-10,10] per
simbolo (dichiarati nel risultato: unsat bounded != prova generale),
esponente intero costante 0..16, funzioni solo Abs (e sqrt su reali).
Domini: int (divisione intera Z3: usare real per identità razionali) e
real. Nessuna rete/file/segreto. Rollback: rimozione dal profilo.
"""
from __future__ import annotations

import ast
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fang_math_parser import (  # noqa: E402
    Rejected,
    convert,
    parse_constraint,
    parse_expression,
    symbols_used,
)

SOLVER_TIMEOUT_MS = 5000
MAX_CONSTRAINTS = 20
MAX_BOUND = 1000
MEMORY_LIMIT_MB = 512
DOMAINS = ("int", "real")


def _z3():
    try:
        import z3
    except ImportError as exc:
        raise Rejected(
            "backend_unavailable: z3 not importable by this interpreter "
            "(profilo matematica: ~/kaprekar1/.venv/bin/python)"
        ) from exc
    return z3


class _Z3Backend:
    def __init__(self, z3, domain: str):
        self.z3 = z3
        self.domain = domain
        make = z3.Int if domain == "int" else z3.Real
        self.symbols = {name: make(name) for name in ("x", "y", "z", "n", "t", "k")}

    def number(self, value):
        if isinstance(value, float):
            if self.domain == "int":
                raise Rejected("float constant in int domain; use domain=real")
            return self.z3.RealVal(str(value))
        return self.z3.IntVal(value) if self.domain == "int" else self.z3.RealVal(value)

    def symbol(self, name):
        return self.symbols[name]

    def constant(self, name):
        raise Rejected(f"constant {name} not representable exactly in Z3 backend")

    def call(self, name, arg):
        if name == "Abs":
            return self.z3.Abs(arg)
        if name == "sqrt" and self.domain == "real":
            return self.z3.Sqrt(arg)
        raise Rejected(f"function {name} not supported by Z3 backend")

    def binop(self, op, left, right):
        if op == "add":
            return left + right
        if op == "sub":
            return left - right
        if op == "mul":
            return left * right
        if op == "div":
            return left / right
        if op == "mod":
            if self.domain != "int":
                raise Rejected("mod only in int domain")
            return left % right
        if op == "pow":
            return self._pow(left, right)
        raise Rejected(f"operator not supported: {op}")

    def _pow(self, left, right):
        z3 = self.z3
        if z3.is_int_value(right):
            exp = right.as_long()
        elif z3.is_rational_value(right) and right.denominator_as_long() == 1:
            exp = right.numerator_as_long()
        else:
            raise Rejected("Z3 exponent must be an integer constant 0..16")
        if not 0 <= exp <= 16:
            raise Rejected("Z3 exponent must be an integer constant 0..16")
        result = self.number(1)
        for _ in range(exp):
            result = result * left
        return result


def _domain(args: dict) -> str:
    domain = args.get("domain", "int")
    if domain not in DOMAINS:
        raise Rejected(f"domain must be one of {DOMAINS}")
    return domain


def _bounds(args: dict) -> tuple[int, int] | None:
    if args.get("bounded", True) is False:
        return None
    lo, hi = args.get("min", -10), args.get("max", 10)
    if (
        isinstance(lo, bool)
        or isinstance(hi, bool)
        or not isinstance(lo, int)
        or not isinstance(hi, int)
        or not -MAX_BOUND <= lo <= hi <= MAX_BOUND
    ):
        raise Rejected(f"bounds must be integers -{MAX_BOUND}<=min<=max<={MAX_BOUND}")
    return lo, hi


def _solver(z3, backend: _Z3Backend, used: set[str], bounds) -> object:
    solver = z3.Solver()
    solver.set(timeout=SOLVER_TIMEOUT_MS)
    if bounds is not None:
        lo, hi = bounds
        for name in sorted(used):
            solver.add(backend.symbols[name] >= lo, backend.symbols[name] <= hi)
    return solver


def _model(z3, solver, backend: _Z3Backend, used: set[str]) -> dict:
    model = solver.model()
    out = {}
    for name in sorted(used):
        value = model.eval(backend.symbols[name], model_completion=True)
        out[name] = str(value)
    return out


def _constraints(args: dict, backend: _Z3Backend, used: set[str]) -> list:
    raw = args.get("constraints") or []
    if not isinstance(raw, list) or len(raw) > MAX_CONSTRAINTS:
        raise Rejected(f"constraints must be a list of at most {MAX_CONSTRAINTS}")
    ops = {
        ast.Lt: lambda a, b: a < b,
        ast.LtE: lambda a, b: a <= b,
        ast.Gt: lambda a, b: a > b,
        ast.GtE: lambda a, b: a >= b,
        ast.Eq: lambda a, b: a == b,
        ast.NotEq: lambda a, b: a != b,
    }
    formulas = []
    for text in raw:
        node = parse_constraint(text)
        used.update(symbols_used(node))
        formulas.append(
            ops[type(node.ops[0])](
                convert(node.left, backend), convert(node.comparators[0], backend)
            )
        )
    return formulas


def _verdict(check, bounded: bool, sat_status: str) -> tuple[str, str]:
    if str(check) == "sat":
        return "sat", sat_status
    if str(check) == "unsat":
        return "unsat", (
            "demonstrated_within_bounds" if bounded else "demonstrated_by_smt_unsat"
        )
    return "unknown", "unresolved"


def tool_z3_counterexample(args: dict) -> dict:
    """Find an assignment where lhs != rhs, or prove none exists (bounded)."""
    z3 = _z3()
    domain, bounds = _domain(args), _bounds(args)
    backend = _Z3Backend(z3, domain)
    lhs_node, rhs_node = parse_expression(args["lhs"]), parse_expression(args["rhs"])
    used = set(symbols_used(lhs_node)) | set(symbols_used(rhs_node))
    lhs, rhs = convert(lhs_node, backend), convert(rhs_node, backend)
    extra = _constraints(args, backend, used)
    solver = _solver(z3, backend, used, bounds)
    solver.add(lhs != rhs, *extra)
    check = solver.check()
    verdict, status = _verdict(check, bounds is not None, "demonstrated_counterexample")
    out = {
        "lhs": args["lhs"],
        "rhs": args["rhs"],
        "domain": domain,
        "bounds": list(bounds) if bounds else None,
        "verdict": verdict,
        "epistemic_status": status,
        "note": "sat = concrete counterexample; unsat bounded proves the "
        "identity only inside the declared bounds/domain",
    }
    if verdict == "sat":
        out["counterexample"] = _model(z3, solver, backend, used)
    return out


def tool_z3_solve_constraints(args: dict) -> dict:
    """Find a model for allowlisted constraints, or unsat/unknown."""
    z3 = _z3()
    domain, bounds = _domain(args), _bounds(args)
    backend = _Z3Backend(z3, domain)
    if not args.get("constraints"):
        raise Rejected("constraints must be a non-empty list")
    used: set[str] = set()
    formulas = _constraints(args, backend, used)
    solver = _solver(z3, backend, used, bounds)
    solver.add(*formulas)
    check = solver.check()
    verdict, status = _verdict(check, bounds is not None, "demonstrated_by_model")
    out = {
        "constraints": args["constraints"],
        "domain": domain,
        "bounds": list(bounds) if bounds else None,
        "verdict": verdict,
        "epistemic_status": status,
    }
    if verdict == "sat":
        out["model"] = _model(z3, solver, backend, used)
    return out


_STR = {"type": "string"}
_DOMAIN_PROP = {"type": "string", "enum": list(DOMAINS), "default": "int"}
_BOUND_PROPS = {
    "bounded": {"type": "boolean", "default": True},
    "min": {"type": "integer", "default": -10},
    "max": {"type": "integer", "default": 10},
    "constraints": {"type": "array", "items": _STR},
}
TOOLS = {
    "z3_counterexample": (
        tool_z3_counterexample,
        "Search a counterexample to lhs==rhs (allowlist, bounded by default)",
        {"lhs": _STR, "rhs": _STR, "domain": _DOMAIN_PROP, **_BOUND_PROPS},
        ["lhs", "rhs"],
    ),
    "z3_solve_constraints": (
        tool_z3_solve_constraints,
        "Solve allowlisted constraints (x*x==2, x>0, ...) with SMT",
        {"domain": _DOMAIN_PROP, **_BOUND_PROPS},
        ["constraints"],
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
        pass
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle, name="fangbridge-z3", version="1.0.0")


if __name__ == "__main__":
    main()
