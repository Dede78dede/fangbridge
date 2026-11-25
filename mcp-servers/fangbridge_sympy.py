#!/usr/bin/env python3
"""FangBridge SymPy — calcolo simbolico per ricerca matematica (Kaprekar).
Tools:
  sympy_simplify(expr) — semplifica espressione simbolica
  sympy_factor(expr)   — fattorizza polinomio
  sympy_expand(expr)   — espande polinomio
  sympy_solve(eq)      — risolve equazione
  sympy_verify(e1,e2)  — verifica equivalenza simbolica (grader, anti-hallucination)
Backend: sympy (puro Python). Uso: verifica di identità su mappe razionali,
polinomi, dinamiche Kaprekar.
"""
import json, sys
from sympy import (
    sympify, simplify, factor, expand, solve, Eq, symbols, SympifyError
)

def _parse(expr: str):
    """Parse expression. Auto-declare common symbols."""
    try:
        return sympify(expr)
    except SympifyError:
        # Auto-declare x, y, z, n, k, a, b, c if used
        for name in "x y z n k a b c t".split():
            if name in expr:
                globals()[name] = symbols(name)
        try:
            return sympify(expr)
        except SympifyError as e:
            raise ValueError(f"Espressione non valida: {e}")

def sympy_simplify(expr: str) -> dict:
    e = _parse(expr)
    result = simplify(e)
    return {"input": expr, "result": str(result)}

def sympy_factor(expr: str) -> dict:
    e = _parse(expr)
    return {"input": expr, "result": str(factor(e))}

def sympy_expand(expr: str) -> dict:
    e = _parse(expr)
    return {"input": expr, "result": str(expand(e))}

def sympy_solve(equation: str) -> dict:
    """Solve equation like 'x**2 - 4' or 'x**2 = 4'."""
    if "=" in equation:
        left, right = equation.split("=", 1)
        eq = Eq(_parse(left.strip()), _parse(right.strip()))
    else:
        eq = Eq(_parse(equation), 0)
    sols = solve(eq)
    return {"input": equation, "solutions": [str(s) for s in sols]}

def sympy_verify(expr1: str, expr2: str) -> dict:
    """Symbolic equivalence check — the grader."""
    e1 = simplify(_parse(expr1))
    e2 = simplify(_parse(expr2))
    diff = simplify(e1 - e2)
    equivalent = diff == 0
    return {
        "expr1": expr1,
        "expr2": expr2,
        "equivalent": bool(equivalent),
        "difference": str(diff),
        "verdict": "IDENTICAL" if equivalent else "DIFFERENT"
    }

TOOLS = [
    ("sympy_simplify", "Semplifica un'espressione simbolica.", {"expr": "str"}),
    ("sympy_factor", "Fattorizza un polinomio.", {"expr": "str"}),
    ("sympy_expand", "Espande un polinomio.", {"expr": "str"}),
    ("sympy_solve", "Risolve un'equazione (es. 'x**2 = 4').", {"equation": "str"}),
    ("sympy_verify", "Verifica equivalenza simbolica tra due espressioni. Grader anti-hallucination.", {"expr1": "str", "expr2": "str"}),
]

def handle(req):
    m = req.get("method", ""); p = req.get("params", {}); rid = req.get("id", 1)
    if m == "tools/list":
        tools_out = []
        for name, desc, params in TOOLS:
            props = {}
            for pname, ptype in params.items():
                props[pname] = {"type": ptype, "description": pname}
            schema = {"type": "object", "properties": props}
            reqd = ["expr"] if "expr" in params else (["expr1", "expr2"] if "expr1" in params else ["equation"])
            schema["required"] = reqd
            tools_out.append({"name": name, "description": desc, "inputSchema": schema})
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": tools_out}}
    if m == "tools/call":
        t = p.get("name", ""); a = p.get("arguments", {})
        try:
            if t == "sympy_simplify": r = sympy_simplify(a["expr"])
            elif t == "sympy_factor": r = sympy_factor(a["expr"])
            elif t == "sympy_expand": r = sympy_expand(a["expr"])
            elif t == "sympy_solve": r = sympy_solve(a["equation"])
            elif t == "sympy_verify": r = sympy_verify(a["expr1"], a["expr2"])
            else: return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(r, ensure_ascii=False)}]}}
        except Exception as e:
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps({"error": str(e)[:200]})}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
