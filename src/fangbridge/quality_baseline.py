"""Fase74 — Scanner AST baseline qualita' (read-only, stdlib).

Conta segnali di debito senza stampare righe sorgente o valori: except
bare/broad/pass, subprocess senza timeout, shell=True, funzioni non
annotate, Any, type:ignore, nosec. Limite dichiarato: timeout passato via
wrapper/**kwargs e Popen.communicate(timeout=...) non rilevati: i flagged
sono candidati da rivedere a mano, non verdetti.
"""
from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path
from typing import Any

SUBPROCESS_FUNCS = {"run", "Popen", "call", "check_call", "check_output",
                    "getoutput", "getstatusoutput"}
FLAGGED_KEYS = ("except_bare", "except_broad", "except_pass",
                "subprocess_calls", "subprocess_no_timeout",
                "subprocess_shell_true")


def scan_file(path: Path) -> Counter[str]:
    counts: Counter[str] = Counter()
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(text)
    except (OSError, SyntaxError):
        counts["unparseable"] += 1
        return counts
    counts["files"] += 1
    counts["loc"] = len(text.splitlines())
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            counts["except_total"] += 1
            if node.type is None:
                counts["except_bare"] += 1
            elif isinstance(node.type, ast.Name) and node.type.id in (
                    "Exception", "BaseException"):
                counts["except_broad"] += 1
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                counts["except_pass"] += 1
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            counts["functions"] += 1
            args = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
            if node.returns is None or any(
                    arg.annotation is None for arg in args
                    if arg.arg not in ("self", "cls")):
                counts["functions_unannotated"] += 1
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else "")
            base = func.value.id if isinstance(func, ast.Attribute) and \
                isinstance(func.value, ast.Name) else ""
            if base == "subprocess" and name in SUBPROCESS_FUNCS:
                counts["subprocess_calls"] += 1
                kwargs = {kw.arg for kw in node.keywords}
                if "timeout" not in kwargs and name != "Popen":
                    counts["subprocess_no_timeout"] += 1
                if any(kw.arg == "shell"
                       and isinstance(kw.value, ast.Constant)
                       and kw.value.value is True
                       for kw in node.keywords):
                    counts["subprocess_shell_true"] += 1
            if name in ("create_subprocess_exec", "create_subprocess_shell"):
                counts["async_subprocess_calls"] += 1
                if name == "create_subprocess_shell":
                    counts["async_subprocess_shell"] += 1
        elif isinstance(node, ast.Name) and node.id == "Any":
            counts["any_refs"] += 1
    counts["type_ignore"] = text.count("type: ignore")
    counts["nosec"] = text.count("nosec")
    return counts


def scan_paths(paths: list[Path]) -> dict[str, Any]:
    totals: Counter[str] = Counter()
    per_area: dict[str, dict[str, int]] = {}
    flagged: dict[str, dict[str, int]] = {}
    for base in paths:
        area: Counter[str] = Counter()
        files = sorted(base.rglob("*.py")) if base.is_dir() else [base]
        for path in files:
            if "__pycache__" in path.parts:
                continue
            counts = scan_file(path)
            area.update(counts)
            if any(counts[key] for key in
                   ("except_bare", "except_pass", "subprocess_no_timeout",
                    "subprocess_shell_true")):
                flagged[str(path)] = {key: counts[key] for key in
                                      FLAGGED_KEYS if counts[key]}
        per_area[str(base)] = dict(sorted(area.items()))
        totals.update(area)
    return {"totals": dict(sorted(totals.items())),
            "per_area": per_area,
            "flagged_files": flagged}
