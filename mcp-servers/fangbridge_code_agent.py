#!/usr/bin/env python3
"""FangBridge Code Agent — read-only code intelligence (Fase260 Batch D).

Hardening contract:
- ``code_self_repair`` is retired: it is not in tools/list, and a direct
  call fails closed (inert) for any arguments. There is no arbitrary
  shell, no caller test command and no file writing anywhere in this
  module; fixing code is a reviewed edit by operator/agent, not a loop
  that overwrites files from model output.
- The safe tools are preserved: deterministic gate review, semantic
  index (AST), reference search, hotspot scoring, semantic chunking,
  anti-pattern guard, review gate decision and multi-agent review.
- File-reading tools accept only regular files under allowlisted roots
  (this repository, ``~/Progetti``), with a code/text extension
  allowlist, a size cap and sensitive-name refusal (env files, keys,
  credential/secret/token material, .ssh/.gnupg). Traversal, symlink
  escape and absolute paths outside the roots are refused before any
  read.
- AI review is explicit: ``code_review`` is deterministic by default
  and sends code to the local LLM gateway only with
  ``include_ai: true``; ``code_multi_review`` is the explicit AI tool.
  The gateway subprocess is a fixed argv (interpreter + gateway path
  inside this repo); no caller string reaches an argv.
- No credentials are read by this module; the gateway child inherits
  the environment and owns provider keys.

No tool here is live/default: the server stays opt-in/excluded in the
catalog, core-lite is unchanged.
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

Result = dict[str, Any]

try:
    from fangbridge_rate_limiter import rate_check as _rate_check_impl

    rate_check: Callable[[str], bool] = _rate_check_impl
except ImportError:
    def rate_check(_ip: str) -> bool:
        return True


BASE_DIR = Path(__file__).resolve().parents[1]
MCP_DIR = Path(__file__).resolve().parent
MAX_FILE_BYTES = 512 * 1024
MAX_CODE_CHARS = 200_000
ALLOWED_EXTENSIONS: frozenset[str] = frozenset({
    ".py", ".md", ".toml", ".json", ".txt", ".rs", ".ts", ".tsx",
    ".js", ".jsx", ".sh", ".yml", ".yaml", ".cfg", ".ini", ".html",
    ".css", ".lean",
})
SENSITIVE_PARTS: frozenset[str] = frozenset({
    ".ssh", ".gnupg", ".aws", ".azure", ".kube",
})
SENSITIVE_NAME_RE = re.compile(
    r"(^\.env($|\.)|secret|credential|private[_-]?key|"
    r"(^|[_-])token([_-]|$)|pass(word|wd)|api[_-]?key)",
    re.IGNORECASE)
SENSITIVE_SUFFIXES: frozenset[str] = frozenset(
    {".pem", ".key", ".p12", ".pfx", ".kdbx"})
SYMBOL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")

_SHELL_TRUE = "shell=" + "True"
_OS_SYSTEM = "os." + "system("


def _allowed_roots() -> list[Path]:
    roots = [BASE_DIR]
    progetti = Path.home() / "Progetti"
    if progetti.is_dir():
        roots.append(progetti)
    resolved: list[Path] = []
    for root in roots:
        try:
            resolved.append(root.resolve())
        except OSError:
            continue
    return resolved


def _validate_code_path(filepath: Any) -> Path | None:
    """Resolve a caller path inside the allowlist, or None (refused)."""
    if not isinstance(filepath, str) or not filepath \
            or len(filepath) > 4096 or "\x00" in filepath \
            or "\n" in filepath:
        return None
    candidate = Path(filepath).expanduser()
    if not candidate.is_absolute():
        candidate = BASE_DIR / candidate
    try:
        resolved = candidate.resolve()
    except OSError:
        return None
    if not any(resolved.is_relative_to(root)
               for root in _allowed_roots()):
        return None
    if any(part in SENSITIVE_PARTS for part in resolved.parts):
        return None
    # Sensitive names anywhere in the path, not only the basename:
    # a secrets/ or .env.d/ directory must not become readable by
    # pointing at an innocuous file inside it.
    if any(SENSITIVE_NAME_RE.search(part) for part in resolved.parts):
        return None
    if resolved.suffix.lower() in SENSITIVE_SUFFIXES:
        return None
    if resolved.suffix.lower() not in ALLOWED_EXTENSIONS:
        return None
    if not resolved.is_file():
        return None
    try:
        if resolved.stat().st_size > MAX_FILE_BYTES:
            return None
    except OSError:
        return None
    return resolved


def _read_code(filepath: Any) -> tuple[Path, str] | Result:
    path = _validate_code_path(filepath)
    if path is None:
        return {"error": "path refused: outside allowlisted roots, "
                         "sensitive, wrong type or too large"}
    try:
        return (path, path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return {"error": "file unreadable as utf-8 text"}


def _ram_ok() -> bool:
    try:
        for line in Path("/proc/meminfo").read_text(
                encoding="utf-8", errors="replace").splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024 > 300
    except (OSError, ValueError, IndexError):
        return True
    return True


def _gateway_call(prompt: str, timeout: int = 60) -> Result | None:
    """Fixed-argv call to the local LLM gateway; prompt via stdin JSON."""
    gateway = MCP_DIR / "llm_gateway.py"
    if not gateway.is_file():
        return None
    req = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "llm_gateway_call",
                   "arguments": {"prompt": prompt, "provider": "phi4"}}})
    try:
        r = subprocess.run([sys.executable, str(gateway)],
                           input=req + "\n", capture_output=True,
                           text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    for line in r.stdout.splitlines():
        try:
            resp = json.loads(line)
            text = resp["result"]["content"][0]["text"]
            data = json.loads(text)
            inner = data.get("text", "{}") if isinstance(data, dict) \
                else "{}"
            parsed = json.loads(inner) if isinstance(inner, str) \
                else inner
            if isinstance(parsed, dict):
                return parsed
            return {"raw": str(parsed)[:500]}
        except (ValueError, KeyError, IndexError, TypeError):
            continue
    return None


# ------------------------------------------------------------ review
def gate_check(filepath: Any) -> Result:
    """Deterministic gate: size, lines, syntax, complexity, security."""
    read = _read_code(filepath)
    if isinstance(read, dict):
        return read
    path, content = read
    lines = content.split("\n")
    gates: dict[str, Result] = {}
    size_kb = len(content) / 1024
    gates["size"] = {"value": round(size_kb, 1), "limit": 50,
                     "ok": size_kb < 50}
    gates["lines"] = {"value": len(lines), "limit": 500,
                      "ok": len(lines) < 500}
    if path.suffix == ".py":
        try:
            ast.parse(content)
            gates["syntax"] = {"ok": True}
        except SyntaxError as exc:
            gates["syntax"] = {"ok": False, "error": str(exc)[:200]}
    else:
        gates["syntax"] = {"ok": True, "note": "non-Python, AST skipped"}
    complexity = sum(content.count(tok) for tok in
                     ("if ", "elif ", "for ", "while ", "except ")) + 1
    gates["complexity"] = {"value": complexity, "limit": 20,
                           "ok": complexity < 20}
    issues: list[str] = []
    if "eval(" in content and "ast.literal_eval" not in content:
        issues.append("eval() detected (use ast.literal_eval)")
    if "exec(" in content:
        issues.append("exec() detected")
    if _SHELL_TRUE in content:
        issues.append("shell-true detected (use list args)")
    if _OS_SYSTEM in content:
        issues.append("os-system detected (use list args)")
    gates["security"] = {"ok": not issues, "issues": issues}
    return {"file": str(path), "gates": gates,
            "passed": all(g.get("ok", True) for g in gates.values())}


def ai_review(filepath: Any) -> Result:
    """Explicit AI review via the local gateway (code leaves process)."""
    read = _read_code(filepath)
    if isinstance(read, dict):
        return read
    _path, content = read
    prompt = (
        "Review this code for bugs, security issues, and design "
        "problems. Be critical. Return JSON: {\"issues\": "
        "[{\"severity\":\"critical|high|medium|low\",\"line\":N,"
        "\"description\":\"...\"}],\"summary\":\"...\"}\n\nCODE:\n"
        + content[:3000])
    result = _gateway_call(prompt)
    if result is None:
        return {"issues": [], "summary": "AI review unavailable"}
    return result


def full_review(filepath: Any, include_ai: Any = False) -> Result:
    """Gate-first review; AI only on explicit include_ai=true."""
    if include_ai is not True and include_ai is not False:
        return {"error": "include_ai must be boolean"}
    gate = gate_check(filepath)
    if "error" in gate:
        return gate
    if include_ai and gate["passed"]:
        ai: Result = ai_review(filepath)
    elif include_ai:
        ai = {"issues": [], "summary": "Gate failed, AI review skipped"}
    else:
        ai = {"issues": [], "summary": "AI review not requested "
                                       "(include_ai=false)"}
    return {"gate": gate, "ai_review": ai, "passed": gate["passed"]}


# ------------------------------------------------------- semantic index
def _parse_python(filepath: Any) -> tuple[Path, str, ast.Module] | Result:
    read = _read_code(filepath)
    if isinstance(read, dict):
        return read
    path, content = read
    if path.suffix != ".py":
        return {"error": "not a Python file"}
    try:
        return (path, content, ast.parse(content))
    except SyntaxError as exc:
        return {"error": f"syntax error: {str(exc)[:200]}"}


def build_call_graph(filepath: Any) -> Result:
    parsed = _parse_python(filepath)
    if isinstance(parsed, dict):
        return parsed
    path, _content, tree = parsed
    functions: list[str] = []
    calls: dict[str, list[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)
    known = set(functions)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            called: list[str] = []
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call):
                    func = sub.func
                    name = func.id if isinstance(func, ast.Name) else \
                        func.attr if isinstance(func, ast.Attribute) \
                        else ""
                    if name in known and name != node.name \
                            and name not in called:
                        called.append(name)
            calls[node.name] = called
    called_anywhere = {c for lst in calls.values() for c in lst}
    return {
        "file": str(path),
        "functions": functions,
        "call_graph": calls,
        "entry_points": [f for f in functions if f not in called_anywhere],
        "leaf_functions": [f for f in functions if not calls.get(f)],
    }


def find_references(filepath: Any, symbol: Any) -> Result:
    if not isinstance(symbol, str) or not SYMBOL_RE.fullmatch(symbol):
        return {"error": "symbol must be a plain identifier"}
    read = _read_code(filepath)
    if isinstance(read, dict):
        return read
    path, content = read
    pattern = re.compile(rf"\b{re.escape(symbol)}\b")
    hits = [{"line": i, "content": line.strip()[:120]}
            for i, line in enumerate(content.split("\n"), 1)
            if pattern.search(line)]
    return {"file": str(path), "symbol": symbol,
            "references": len(hits), "lines": hits[:20]}


def get_dependencies(filepath: Any) -> Result:
    parsed = _parse_python(filepath)
    if isinstance(parsed, dict):
        return parsed
    path, _content, tree = parsed
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    imports = sorted(set(imports))
    return {"file": str(path), "imports": imports,
            "stdlib": [i for i in imports
                       if not any(p in i for p in
                                  ("fangbridge", "llm", "openfang",
                                   "engram"))]}


def semantic_index(filepath: Any) -> Result:
    read = _read_code(filepath)
    if isinstance(read, dict):
        return read
    path, _content = read
    return {"call_graph": build_call_graph(filepath),
            "dependencies": get_dependencies(filepath),
            "file": str(path)}


# ------------------------------------------------------ retired repair
def self_repair(*_args: Any, **_kwargs: Any) -> Result:
    """Retired in Fase260: inert for any input, nothing executed."""
    return {"error": "code_self_repair retired (Fase260): fail-closed, "
                     "no shell, no test command, no file writes; use "
                     "code_review/code_guard and a reviewed edit",
            "executed": False, "fixed": False}


# ------------------------------------------------------- multi review
def multi_agent_review(filepath: Any) -> Result:
    """Explicit 3-role AI review via the local gateway."""
    read = _read_code(filepath)
    if isinstance(read, dict):
        return read
    path, content = read
    code = content[:2000]
    prompts = {
        "proponent": "You are a Code Proponent. Review this code and "
                     "propose 3 improvements. Return JSON: "
                     "{\"proposals\": [{\"title\":\"...\","
                     "\"description\":\"...\",\"benefit\":\"...\"}], "
                     "\"score\": 1-10}\n\nCODE:\n" + code,
        "opponent": "You are a Code Opponent. Criticize proposals for "
                    "this code. Find flaws, over-engineering, or risks. "
                    "Return JSON: {\"critiques\": [{\"proposal\":\"...\","
                    "\"flaw\":\"...\",\"severity\":\"low|medium|high\"}]}"
                    "\n\nCODE:\n" + code,
        "moderator": "You are a Code Moderator. Review this code and "
                     "decide which improvements should be implemented. "
                     "Return JSON: {\"accepted\": [...], "
                     "\"rejected\": [...], \"final_score\": 1-10, "
                     "\"summary\": \"...\"}\n\nCODE:\n" + code,
    }
    agents: dict[str, Result] = {}
    for role, prompt in prompts.items():
        agents[role] = _gateway_call(prompt, timeout=45) or \
            {"error": "agent unavailable"}
    proposals = agents["proponent"].get("proposals", [])
    critiques = agents["opponent"].get("critiques", [])
    accepted = agents["moderator"].get("accepted", [])
    return {
        "file": str(path),
        "agents": agents,
        "summary": {
            "proposals": len(proposals) if isinstance(proposals, list)
            else 0,
            "critiques": len(critiques) if isinstance(critiques, list)
            else 0,
            "accepted": len(accepted) if isinstance(accepted, list)
            else 0,
            "score": agents["moderator"].get("final_score", 0),
        },
    }


# ------------------------------------------------------------- hotspot
def hotspot_score(file_path: Any) -> Result:
    parsed = _parse_python(file_path)
    if isinstance(parsed, dict):
        return {"score": 0, "level": "unknown",
                "error": parsed.get("error", "unreadable")}
    _path, content, tree = parsed
    node_count = sum(1 for _ in ast.walk(tree))
    branches = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.For, ast.While,
                             ast.ExceptHandler)):
            branches += 1
        elif isinstance(node, ast.BoolOp):
            branches += len(node.values) - 1
    lines = len(content.splitlines())
    score = node_count * 0.3 + branches * 2 + lines * 0.1
    level = ("simple" if score < 50 else "moderate" if score < 150
             else "complex" if score < 300 else "critical")
    return {"score": round(score, 1), "level": level,
            "nodes": node_count, "branches": branches, "lines": lines}


def route_by_hotspot(score_data: Result) -> Result:
    routing: dict[str, Result] = {
        "simple": {"model": "phi4", "depth": "quick",
                   "max_tokens": 1000},
        "moderate": {"model": "gemini", "depth": "standard",
                     "max_tokens": 2000},
        "complex": {"model": "deepseek", "depth": "deep",
                    "max_tokens": 4000},
        "critical": {"model": "deepseek", "depth": "full_audit",
                     "max_tokens": 8000,
                     "reviewers": ["security", "architecture",
                                   "performance"]},
    }
    level = score_data.get("level", "moderate")
    return routing.get(level if isinstance(level, str) else "moderate",
                       routing["moderate"])


# --------------------------------------------------------------- chunk
def _validate_code_text(code: Any) -> str | None:
    if not isinstance(code, str) or len(code) > MAX_CODE_CHARS:
        return None
    return code


def semantic_chunks(code: Any, max_chunk: int = 2000) -> Result:
    text = _validate_code_text(code)
    if text is None:
        return {"error": "code must be a string within the size cap"}
    if not isinstance(max_chunk, int) or isinstance(max_chunk, bool) \
            or not 200 <= max_chunk <= 20000:
        return {"error": "max_chunk out of range"}
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for line in text.split("\n"):
        stripped = line.rstrip()
        is_boundary = bool(stripped) and not stripped[0].isspace() and \
            (stripped.startswith(("def ", "class ", "@")))
        if (is_boundary or current_len + len(stripped) > max_chunk) \
                and current_len > 500:
            chunks.append("\n".join(current))
            current = [stripped]
            current_len = len(stripped)
        else:
            current.append(stripped)
            current_len += len(stripped) + 1
    if current:
        chunks.append("\n".join(current))
    total = len(text.split("\n"))
    return {"chunks": len(chunks), "total_lines": total,
            "avg_chunk_size": sum(len(c.split("\n")) for c in chunks)
            // max(1, len(chunks))}


# --------------------------------------------------------------- guard
ANTI_PATTERNS: list[tuple[str, list[str], str]] = [
    ("hardcoded_secret",
     ["pass" + "word=", "secret=", "api" + "_key=", "token=",
      "private_key="], "HIGH"),
    ("debug_print", ["print("], "LOW"),
    ("bare_except", ["except:"], "MEDIUM"),
    ("mutable_default", ["=[]", "={}"], "MEDIUM"),
    ("eval_usage", ["eval("], "CRITICAL"),
    ("exec_usage", ["exec("], "CRITICAL"),
    ("sql_injection", ["execute(", "cursor.execute("], "HIGH"),
    ("os_system", [_OS_SYSTEM], "MEDIUM"),
    ("subprocess_shell", [_SHELL_TRUE], "HIGH"),
    ("pickle_load", ["pickle.load", "pickle.loads"], "HIGH"),
    ("assert_production", ["assert "], "LOW"),
    ("global_state", ["global "], "MEDIUM"),
    ("large_class", ["class "], "INFO"),
]


def scan_codeguard(code: Any) -> Result:
    text = _validate_code_text(code)
    if text is None:
        return {"error": "code must be a string within the size cap"}
    lower = text.lower()
    findings: list[Result] = []
    for name, patterns, severity in ANTI_PATTERNS:
        for pattern in patterns:
            count = lower.count(pattern.lower())
            if count:
                findings.append({"pattern": name, "severity": severity,
                                 "match": pattern,
                                 "count": min(count, 10)})
    by_severity = {sev: sum(1 for f in findings
                            if f["severity"] == sev)
                   for sev in ("CRITICAL", "HIGH", "MEDIUM", "LOW",
                               "INFO")}
    return {"total_findings": len(findings), "by_severity": by_severity,
            "findings": findings[:20]}


# ---------------------------------------------------------------- gate
def gate_decision(review: Any) -> Result:
    """AIT gate: a review with critical/high issues blocks apply."""
    if isinstance(review, str):
        if len(review) > MAX_CODE_CHARS:
            return {"allowed": False, "reason": "review too large"}
        try:
            review = json.loads(review) if review else {}
        except ValueError:
            return {"allowed": False, "reason": "review is not JSON"}
    if not isinstance(review, dict):
        return {"allowed": False, "reason": "review must be an object"}
    if review.get("passed") is False:
        return {"allowed": False, "reason": "gate failed"}
    issues = review.get("issues", [])
    if not isinstance(issues, list):
        return {"allowed": False, "reason": "issues must be a list"}
    blocking = [i for i in issues if isinstance(i, dict)
                and str(i.get("severity", "")).lower()
                in ("critical", "high")]
    if blocking:
        return {"allowed": False,
                "reason": f"{len(blocking)} critical/high issue(s)"}
    return {"allowed": True, "reason": "no critical/high issues"}


def _hotspot_tool(file_path: Any) -> Result:
    score = hotspot_score(file_path)
    return {"hotspot": score, "routing": route_by_hotspot(score)}


# ----------------------------------------------------------------- MCP
TOOLS: list[tuple[str, str, dict[str, Any], list[str]]] = [
    ("code_review", "Gate-first deterministic review; AI only with "
                    "include_ai=true",
     {"filepath": {"type": "string"},
      "include_ai": {"type": "boolean"}}, ["filepath"]),
    ("code_semantic_index", "AST call graph + dependencies (read-only)",
     {"filepath": {"type": "string"}}, ["filepath"]),
    ("code_find_refs", "Find references to a plain identifier",
     {"filepath": {"type": "string"}, "symbol": {"type": "string"}},
     ["filepath", "symbol"]),
    ("code_hotspot", "AST complexity scoring + routing",
     {"file": {"type": "string"}}, ["file"]),
    ("code_chunk", "Semantic chunking of supplied code text",
     {"code": {"type": "string"}}, ["code"]),
    ("code_guard", "Anti-pattern regex scan of supplied code text",
     {"code": {"type": "string"}}, ["code"]),
    ("code_gate", "Review gate decision: critical/high blocks apply",
     {"review_json": {"type": "string"}}, []),
    ("code_multi_review", "Explicit 3-role AI review via local gateway",
     {"filepath": {"type": "string"}}, ["filepath"]),
]


def _schema(tool: tuple[str, str, dict[str, Any], list[str]]) -> Result:
    name, desc, props, required = tool
    return {"name": name, "description": desc,
            "inputSchema": {"type": "object", "properties": props,
                            "required": required}}


def handle(req: dict[str, Any]) -> Result:
    method = req.get("method", "")
    rid = req.get("id", 0)
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid,
                "result": {"tools": [_schema(t) for t in TOOLS]}}
    if method != "tools/call":
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": "method not found"}}
    if not _ram_ok():
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": 503,
                          "message": "System busy — low RAM, retry later"}}
    client_ip = req.get("client_ip", "127.0.0.1")
    if not rate_check(client_ip if isinstance(client_ip, str)
                      else "127.0.0.1"):
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": 429, "message": "Too Many Requests"}}
    params = req.get("params", {})
    if not isinstance(params, dict):
        params = {}
    name = params.get("name", "")
    args = params.get("arguments", {})
    if not isinstance(args, dict):
        args = {}
    handlers: dict[str, Callable[[], Result]] = {
        "code_review": lambda: full_review(
            args.get("filepath"), args.get("include_ai", False)),
        "code_semantic_index": lambda: semantic_index(
            args.get("filepath")),
        "code_find_refs": lambda: find_references(
            args.get("filepath"), args.get("symbol")),
        "code_self_repair": lambda: self_repair(
            args.get("filepath"), args.get("test_command")),
        "code_multi_review": lambda: multi_agent_review(
            args.get("filepath")),
        "code_hotspot": lambda: _hotspot_tool(args.get("file")),
        "code_chunk": lambda: semantic_chunks(args.get("code")),
        "code_guard": lambda: scan_codeguard(args.get("code")),
        "code_gate": lambda: gate_decision(args.get("review_json", {})),
    }
    try:
        result: Result = handlers[name]() if name in handlers \
            else {"error": "unknown tool"}
    except Exception as exc:
        result = {"error": f"tool failed: {type(exc).__name__}"}
    return {"jsonrpc": "2.0", "id": rid,
            "result": {"content": [{
                "type": "text",
                "text": json.dumps(result, ensure_ascii=False,
                                   default=str)}]}}


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)  # type: ignore[no-untyped-call]
