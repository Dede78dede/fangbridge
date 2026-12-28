# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Code Quality - Complexity, PEP8, smell detection, maintainability scoring.
Inspired by HotspotTriage + PyLint + Radon + CodeClimate."""

import json
import sys

from fangbridge_rate_limiter import rate_check


def analyze_complexity(code):
    """Quick McCabe cyclomatic + Halstead-style complexity."""
    import ast

    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return {"error": str(e)}

    # Cyclomatic: count decision points
    decisions = 0
    operators = 0
    operands = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.With)):
            decisions += 1
        elif isinstance(node, ast.BoolOp):
            decisions += len(node.values) - 1
        elif isinstance(node, ast.BinOp):
            operators += 1
        elif isinstance(node, ast.UnaryOp):
            operators += 1
        elif isinstance(node, ast.Name):
            operands += 1
        elif isinstance(node, ast.Constant):
            operands += 1

    lines = len(code.split("\n"))
    funcs = sum(
        1
        for _ in ast.walk(tree)
        if isinstance(_, (ast.FunctionDef, ast.AsyncFunctionDef))
    )
    classes = sum(1 for _ in ast.walk(tree) if isinstance(_, ast.ClassDef))

    # Maintainability Index (simplified)
    # MI = 171 - 5.2*ln(V) - 0.23*G - 16.2*ln(LOC)
    import math

    V = (
        (operators + operands) * math.log2(max(operators + operands, 2))
        if operators + operands > 0
        else 0
    )
    G = decisions + 1
    LOC = lines
    MI = max(
        0,
        min(
            100,
            171 - 5.2 * math.log(max(V, 2)) - 0.23 * G - 16.2 * math.log(max(LOC, 2)),
        ),
    )

    # Scoring
    indicators = {
        "cyclomatic": G,
        "volume": round(V, 1),
        "lines": LOC,
        "functions": funcs,
        "classes": classes,
        "maintainability": round(MI, 1),
    }

    # Grade
    if MI > 85:
        grade = "A"
    elif MI > 65:
        grade = "B"
    elif MI > 40:
        grade = "C"
    elif MI > 25:
        grade = "D"
    else:
        grade = "F"

    return {"grade": grade, "score": round(MI, 1), "indicators": indicators}


def pep8_check(code):
    """Quick PEP8 style check (simplified)."""
    issues = []
    for i, line in enumerate(code.split("\n"), 1):
        stripped = line.rstrip()
        if len(stripped) > 88:
            issues.append(
                {"line": i, "issue": f"Line too long ({len(stripped)} > 88 chars)"}
            )
        if stripped != stripped.rstrip():
            issues.append({"line": i, "issue": "Trailing whitespace"})
        if stripped.startswith(("    ", "\t")) and not stripped.startswith("    "):
            issues.append(
                {"line": i, "issue": "Mixed tabs/spaces or non-4-space indent"}
            )
        if "except:" in stripped:
            issues.append({"line": i, "issue": "Bare except (PEP8 E722)"})
        if stripped.endswith(";") and not stripped.startswith("#"):
            issues.append({"line": i, "issue": "Semicolon line ending"})
    return {"issues": len(issues), "details": issues[:25]}


def detect_smells(code):
    """Code smell detection."""
    smells = []

    # Large function (heuristic: >20 lines between def and next def/class)
    lines = code.split("\n")
    in_func = False
    func_lines = 0
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("def "):
            in_func = True
            func_lines = 0
        elif stripped.startswith("class ") or stripped.startswith("def "):
            if func_lines > 20:
                smells.append(f"Long function: {func_lines} lines")
            func_lines = 0
        elif in_func:
            func_lines += 1

    # Too many parameters (>5)
    import re

    for m in re.finditer(r"def (\w+)\(([^)]*)\)", code):
        params = [
            p.strip()
            for p in m.group(2).split(",")
            if p.strip() and not p.strip().startswith("self")
        ]
        if len(params) > 5:
            smells.append(f"Too many params in {m.group(1)}: {len(params)}")

    # Deep nesting (>4 levels)
    max_nest = 0
    current_nest = 0
    for line in lines:
        stripped = line.lstrip()
        indent = len(line) - len(stripped)
        current_nest = indent // 4
        if current_nest > max_nest:
            max_nest = current_nest
    if max_nest > 4:
        smells.append(f"Deep nesting: {max_nest} levels")

    # Duplicate code (simplified: identical lines)
    seen_lines = {}
    dupes = 0
    for line in lines:
        stripped = line.strip()
        if stripped and len(stripped) > 10:
            seen_lines[stripped] = seen_lines.get(stripped, 0) + 1
            if seen_lines[stripped] == 3:
                dupes += 1

    if dupes > 0:
        smells.append(f"Duplicate code: {dupes} lines repeated 3+ times")

    return {"smells": len(smells), "details": smells}


def maintainability_score(code):
    """Combined quality scoring."""
    complexity = analyze_complexity(code)
    pep8 = pep8_check(code)
    smells = detect_smells(code)

    # Weighted score
    mi = complexity.get("score", 50)
    pep8_penalty = min(15, pep8["issues"] * 2)
    smell_penalty = min(20, smells["smells"] * 5)

    final = max(0, mi - pep8_penalty - smell_penalty)

    return {
        "final_score": round(final, 1),
        "grade": "A"
        if final > 85
        else "B"
        if final > 65
        else "C"
        if final > 40
        else "D"
        if final > 25
        else "F",
        "components": {
            "maintainability": round(mi, 1),
            "pep8_issues": pep8["issues"],
            "code_smells": smells["smells"],
        },
        "details": {
            "complexity": complexity.get("indicators", {}),
            "pep8": pep8["details"][:10],
            "smells": smells["details"],
        },
    }


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if not rate_check(req.get("client_ip", "127.0.0.1")):
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "error": {"code": 429, "message": "Too Many Requests"},
        }
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "quality_complexity",
                        "description": "Cyclomatic + Halstead + Maintainability Index",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"code": {"type": "string"}},
                            "required": ["code"],
                        },
                    },
                    {
                        "name": "quality_pep8",
                        "description": "PEP8 style check (line length, whitespace, tabs)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"code": {"type": "string"}},
                            "required": ["code"],
                        },
                    },
                    {
                        "name": "quality_smells",
                        "description": "Code smell detection (long func, many params, deep nest, dupes)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"code": {"type": "string"}},
                            "required": ["code"],
                        },
                    },
                    {
                        "name": "quality_score",
                        "description": "Combined maintainability scoring (A-F grade)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"code": {"type": "string"}},
                            "required": ["code"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "quality_complexity":
            r = analyze_complexity(a["code"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "quality_pep8":
            r = pep8_check(a["code"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "quality_smells":
            r = detect_smells(a["code"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "quality_score":
            r = maintainability_score(a["code"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for l in sys.stdin:
        if not l.strip():
            continue
        try:
            req = json.loads(l)
            sys.stdout.write(json.dumps(handle(req)) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 0,
                        "error": {"code": -32000, "message": str(e)},
                    }
                )
                + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
