#!/usr/bin/env python3
"""FangBridge CodeGraph — structural map via stdlib ast. Zero deps (YAGNI).
Replaces tree-sitter solutions for Python codebases.
Tools:
  codegraph_build(path)  — one-time AST scan: defs, imports, calls per file
  codegraph_query(q)     — structural queries: where defined, who calls, imports
Cache: ~/.deepseek/data/codegraph.json
"""

import ast
import json
import os
import re

CACHE = os.path.expanduser("~/.deepseek/data/codegraph.json")
SKIP = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "target",
    "build",
    "dist",
    "snap",
    ".cache",
    ".local",
    ".pki",
    ".ssh",
    ".vscode",
    ".anyRemote",
    "PhoneBackup",
    "PhoneMount",
}


def _py_files(root):
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        for f in files:
            if f.endswith(".py"):
                yield os.path.join(dirpath, f)


def build(root: str) -> dict:
    root = os.path.expanduser(root)
    graph = {"root": root, "files": {}, "count": 0}
    for fpath in _py_files(root):
        rel = os.path.relpath(fpath, root)
        try:
            with open(fpath) as f:
                tree = ast.parse(f.read())
        except Exception:
            continue
        defs, calls, imports = [], [], []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defs.append(node.name)
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    calls.append(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    calls.append(node.func.attr)
            elif isinstance(node, ast.Import):
                imports += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                imports.append(node.module or ".")
        graph["files"][rel] = {
            "defs": defs,
            "imports": imports,
            "calls": list(set(calls)),
            "n_defs": len(defs),
        }
    graph["count"] = len(graph["files"])
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE, "w") as f:
        json.dump(graph, f)
    return {"built": graph["count"], "files": graph["count"], "cache": CACHE}


def _load():
    try:
        with open(CACHE) as f:
            return json.load(f)
    except Exception:
        return {"files": {}}


def query(q: str) -> dict:
    """Structural queries. Patterns: 'where is X', 'who calls X', 'what imports X'."""
    g = _load()
    files = g.get("files", {})
    ql = q.lower()
    m = re.search(r"(?:where is|dove .*|definizione di)\s+(\w+)", ql)
    if m:
        name = m.group(1)
        hits = [f for f, d in files.items() if name in d.get("defs", [])]
        return {
            "type": "definition",
            "name": name,
            "found_in": hits[:10],
            "count": len(hits),
        }
    m = re.search(r"(?:who calls|chi chiama)\s+(\w+)", ql)
    if m:
        name = m.group(1)
        hits = [f for f, d in files.items() if name in d.get("calls", [])]
        return {
            "type": "callers",
            "name": name,
            "found_in": hits[:10],
            "count": len(hits),
        }
    m = re.search(r"(?:what imports|import di)\s+(\w+)", ql)
    if m:
        name = m.group(1)
        hits = [
            f for f, d in files.items() if any(name in i for i in d.get("imports", []))
        ]
        return {
            "type": "imports",
            "name": name,
            "found_in": hits[:10],
            "count": len(hits),
        }
    # Free-text: search defs and file names
    hits = []
    for f, d in files.items():
        if ql in f.lower() or any(ql in s.lower() for s in d.get("defs", [])):
            hits.append(f)
    return {
        "type": "search",
        "query": q,
        "found_in": hits[:15],
        "count": len(hits),
        "hint": "Usa: 'where is X' | 'who calls X' | 'what imports X'",
    }


def handle(req):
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
                        "name": "codegraph_build",
                        "description": "One-time structural scan of a Python project: function/class definitions, calls, imports per file. Cached locally, zero API calls.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "path": {
                                    "type": "string",
                                    "description": "Project root directory",
                                }
                            },
                            "required": ["path"],
                        },
                    },
                    {
                        "name": "codegraph_query",
                        "description": "Query the structural graph: 'where is X' (definition), 'who calls X' (callers), 'what imports X'. Avoids re-reading files.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "q": {
                                    "type": "string",
                                    "description": "Structural question",
                                }
                            },
                            "required": ["q"],
                        },
                    },
                ]
            },
        }
    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})
        try:
            r = build(a["path"]) if t == "codegraph_build" else query(a.get("q", ""))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(r, ensure_ascii=False)}
                    ]
                },
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps({"error": str(e)[:200]})}
                    ]
                },
            }
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
