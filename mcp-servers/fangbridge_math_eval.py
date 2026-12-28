#!/usr/bin/env python3
"""
FangBridge Math Evaluator — Calcoli deterministici via qalc/bc.
Gli LLM sbagliano i calcoli. Questo tool è infallibile.
Usa qalc (con unità di misura) o bc (fallback aritmetica base).
0€, ~5 MB RAM.
"""

import subprocess


def math_eval(expression: str) -> dict:
    """Evaluate a mathematical expression deterministically."""

    # Try qalc first (supports units, currencies, functions)
    try:
        r = subprocess.run(
            ["qalc", "-t", expression], capture_output=True, text=True, timeout=10
        )
        if r.returncode == 0 and r.stdout.strip():
            return {
                "method": "qalc",
                "expression": expression,
                "result": r.stdout.strip(),
            }
    except Exception:
        pass

    # Fallback: bc (basic arithmetic)
    try:
        r = subprocess.run(
            ["bc", "-l"],
            input=expression + "\n",
            capture_output=True,
            text=True,
            timeout=5,
        )
        if r.returncode == 0:
            return {
                "method": "bc",
                "expression": expression,
                "result": r.stdout.strip(),
            }
    except Exception:
        pass

    # Last resort: Python eval (safe subset)
    try:
        safe_globals = {"__builtins__": {}}
        result = eval(expression.replace("^", "**"), safe_globals)
        return {"method": "python", "expression": expression, "result": str(result)}
    except Exception:
        pass

    return {"error": f"Cannot evaluate: {expression}"}


def math_convert(value: float, from_unit: str, to_unit: str) -> dict:
    """Convert between units using qalc."""
    try:
        expr = f"{value} {from_unit} to {to_unit}"
        r = subprocess.run(
            ["qalc", "-t", expr], capture_output=True, text=True, timeout=10
        )
        if r.returncode == 0:
            return {
                "from": f"{value} {from_unit}",
                "to": f"{to_unit}",
                "result": r.stdout.strip(),
            }
    except Exception:
        pass
    return {"error": "qalc not available"}


# ═══ MCP Handler ═══
import json


def handle(req: dict) -> dict:
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)

    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "math_eval",
                        "description": "Evaluate math expression deterministically via qalc/bc. Supports units, currencies, physics.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"expression": {"type": "string"}},
                            "required": ["expression"],
                        },
                    },
                    {
                        "name": "math_convert",
                        "description": "Convert between units (currency, length, weight, temperature...) via qalc.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "value": {"type": "number"},
                                "from_unit": {"type": "string"},
                                "to_unit": {"type": "string"},
                            },
                            "required": ["value", "from_unit", "to_unit"],
                        },
                    },
                ]
            },
        }

    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "math_eval":
            r = math_eval(a.get("expression", ""))
        elif t == "math_convert":
            r = math_convert(
                a.get("value", 0), a.get("from_unit", ""), a.get("to_unit", "")
            )
        else:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "error": {"code": -32601, "message": "Unknown"},
            }
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {"content": [{"type": "text", "text": json.dumps(r, indent=2)}]},
        }

    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
