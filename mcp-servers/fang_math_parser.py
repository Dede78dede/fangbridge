#!/usr/bin/env python3
"""Restricted math expression parser shared by FangBridge SymPy/Z3 servers.

Fase 32 (report 48/51): the model never reaches ``sympify``/``parse_expr``
or ``eval``. Input text is parsed with :mod:`ast`, validated node by node
against an allowlist, then converted by a backend (SymPy or Z3) through
callbacks. Stdlib only, so property tests run in any interpreter.

Allowlist: symbols ``x y z n t k``, constants ``pi E phi I`` (backend may
reject, e.g. Z3 rejects ``I``/``phi``), functions ``sqrt Abs sin cos exp
log factorial`` (backend may reject), operators ``+ - * / ** %`` and unary
sign. Constraints add one comparison (``< <= > >= == !=``).

Bounds: length, node count, depth, constant magnitude, numeric exponent
and estimated numeric result size are all capped before conversion.
"""

from __future__ import annotations

import ast
import math

MAX_EXPR_LEN = 500
MAX_NODES = 200
MAX_DEPTH = 32
MAX_CONSTANT = 10**12
MAX_EXPONENT = 64
MAX_RESULT_DIGITS = 1000
MAX_FACTORIAL_ARG = 1000

SYMBOLS = ("x", "y", "z", "n", "t", "k")
CONSTANTS = ("pi", "E", "phi", "I")
FUNCTIONS = ("sqrt", "Abs", "sin", "cos", "exp", "log", "factorial")
BINOPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod)
COMPARE_OPS = (ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq)


class Rejected(ValueError):  # noqa: N818 - nome breve usato in tutti i tool
    """Input outside the allowlist/bounds: typed rejection, never exec."""


def _check_tree(tree: ast.AST) -> None:
    nodes = list(ast.walk(tree))
    if len(nodes) > MAX_NODES:
        raise Rejected("expression too complex (node limit)")

    def depth(node: ast.AST, level: int) -> None:
        if level > MAX_DEPTH:
            raise Rejected("expression too deep")
        for child in ast.iter_child_nodes(node):
            depth(child, level + 1)

    depth(tree, 0)


def _numeric_value(node: ast.AST) -> float | None:
    """Constant-fold a purely numeric subtree for bound checks.

    Returns None when the subtree contains symbols/functions. Raises
    Rejected when a numeric sub-result would be absurdly large, so a
    backend never materialises e.g. ``(10**12)**64``.
    """
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise Rejected("only numeric constants allowed")
        if isinstance(node.value, float) and not math.isfinite(node.value):
            raise Rejected("non-finite constant not allowed")
        if abs(node.value) > MAX_CONSTANT:
            raise Rejected("constant too large")
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        val = _numeric_value(node.operand)
        return None if val is None else (val if isinstance(node.op, ast.UAdd) else -val)
    if isinstance(node, ast.BinOp) and isinstance(node.op, BINOPS):
        left, right = _numeric_value(node.left), _numeric_value(node.right)
        if isinstance(node.op, ast.Pow) and right is not None and abs(right) > MAX_EXPONENT:
            raise Rejected("exponent too large")
        if left is None or right is None:
            return None
        return _numeric_binop(node.op, left, right)
    return None


def _numeric_binop(op: ast.operator, left: float, right: float) -> float:
    if isinstance(op, ast.Pow):
        if left != 0 and abs(right) * math.log10(abs(left) + 1) > MAX_RESULT_DIGITS:
            raise Rejected("numeric result too large")
        try:
            return float(left**right)
        except (OverflowError, ZeroDivisionError, ValueError) as exc:
            raise Rejected(f"numeric power not allowed: {exc}") from exc
    if isinstance(op, (ast.Div, ast.Mod)) and right == 0:
        raise Rejected("division by zero")
    result = {
        ast.Add: left + right,
        ast.Sub: left - right,
        ast.Mult: left * right,
        ast.Div: left / right,
        ast.Mod: left % right,
    }[type(op)]
    if not math.isfinite(result) or abs(result) > 10**MAX_RESULT_DIGITS:
        raise Rejected("numeric result too large")
    return result


def _validate(node: ast.AST) -> None:
    if isinstance(node, ast.Constant):
        _numeric_value(node)
        return
    if isinstance(node, ast.Name):
        if node.id not in SYMBOLS and node.id not in CONSTANTS:
            raise Rejected(f"name not allowed: {node.id}")
        return
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        _validate(node.operand)
        _numeric_value(node)
        return
    if isinstance(node, ast.BinOp) and isinstance(node.op, BINOPS):
        _validate(node.left)
        _validate(node.right)
        _numeric_value(node)  # exponent / size bounds
        return
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in FUNCTIONS
        and len(node.args) == 1
        and not node.keywords
    ):
        _validate(node.args[0])
        if node.func.id == "factorial":
            val = _numeric_value(node.args[0])
            if val is not None and not 0 <= val <= MAX_FACTORIAL_ARG:
                raise Rejected("factorial argument out of bounds")
        return
    raise Rejected(f"construct not allowed: {type(node).__name__}")


def parse_expression(text: str) -> ast.expr:
    """Validate ``text`` and return its AST body (no evaluation)."""
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_EXPR_LEN:
        raise Rejected("expression empty or too long")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise Rejected(f"syntax error: {exc.msg}") from exc
    _check_tree(tree)
    _validate(tree.body)
    return tree.body


def parse_constraint(text: str) -> ast.Compare:
    """Validate ``lhs <op> rhs`` with a single allowlisted comparison."""
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_EXPR_LEN:
        raise Rejected("constraint empty or too long")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise Rejected(f"syntax error: {exc.msg}") from exc
    _check_tree(tree)
    node = tree.body
    if (
        not isinstance(node, ast.Compare)
        or len(node.ops) != 1
        or not isinstance(node.ops[0], COMPARE_OPS)
        or len(node.comparators) != 1
    ):
        raise Rejected("constraint must be a single comparison lhs <op> rhs")
    _validate(node.left)
    _validate(node.comparators[0])
    return node


def convert(node: ast.AST, backend) -> object:
    """Convert a validated AST via backend callbacks.

    Backend interface: ``number(value)``, ``symbol(name)``,
    ``constant(name)``, ``call(name, arg)``, ``binop(op_name, left, right)``
    with op_name in add/sub/mul/div/pow/mod. Backends raise Rejected for
    constructs they cannot represent exactly.
    """
    if isinstance(node, ast.Constant):
        return backend.number(node.value)
    if isinstance(node, ast.Name):
        if node.id in SYMBOLS:
            return backend.symbol(node.id)
        return backend.constant(node.id)
    if isinstance(node, ast.UnaryOp):
        val = convert(node.operand, backend)
        return val if isinstance(node.op, ast.UAdd) else backend.binop("sub", backend.number(0), val)
    if isinstance(node, ast.BinOp):
        op_name = {
            ast.Add: "add",
            ast.Sub: "sub",
            ast.Mult: "mul",
            ast.Div: "div",
            ast.Pow: "pow",
            ast.Mod: "mod",
        }[type(node.op)]
        return backend.binop(op_name, convert(node.left, backend), convert(node.right, backend))
    if isinstance(node, ast.Call):
        return backend.call(node.func.id, convert(node.args[0], backend))  # type: ignore[attr-defined]
    raise Rejected(f"construct not allowed: {type(node).__name__}")


def symbols_used(node: ast.AST) -> list[str]:
    """Allowlisted symbol names present in a validated AST, sorted."""
    return sorted(
        {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and n.id in SYMBOLS}
    )
