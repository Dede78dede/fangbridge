# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Code Intelligence MCP — parse, compile, index."""

import ast
import glob as g
import json
import os
import re
import subprocess
import sys
import tempfile

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
CODEBASE = os.path.expanduser("~/.deepseek")


def parse_py(fp):
    try:
        with open(fp) as f:
            tree = ast.parse(f.read())
        funcs = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        classes = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
        return {
            "file": fp,
            "functions": funcs,
            "classes": classes,
            "lines": len(tree.body),
        }
    except Exception as e:
        return {"file": fp, "error": str(e)}


def parse_rs(fp):
    try:
        with open(fp) as f:
            c = f.read()
        funcs = re.findall(r"^\s*(?:pub\s+)?fn\s+(\w+)", c, re.MULTILINE)
        structs = re.findall(r"^\s*(?:pub\s+)?struct\s+(\w+)", c, re.MULTILINE)
        traits = re.findall(r"^\s*(?:pub\s+)?trait\s+(\w+)", c, re.MULTILINE)
        return {
            "file": fp,
            "functions": funcs,
            "structs": structs,
            "traits": traits,
            "lines": len(c.split("\n")),
        }
    except Exception as e:
        return {"file": fp, "error": str(e)}


def rustc_check(src, name="test"):
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(f"{tmp}/src")
        with open(f"{tmp}/Cargo.toml", "w") as f:
            f.write(f'[package]\nname="{name}"\nversion="0.1.0"\nedition="2021"\n')
        with open(f"{tmp}/src/main.rs", "w") as f:
            f.write(src)
        try:
            r = subprocess.run(
                ["cargo", "check", "--message-format=short"],
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=30,
            )
            diags = [
                l.strip()
                for l in r.stderr.split("\n")
                if l.strip() and ("error" in l.lower() or "warning" in l.lower())
            ]
            return {"compiled": r.returncode == 0, "diagnostics": diags[:15]}
        except Exception:
            return {"compiled": False, "error": "timeout or cargo missing"}


def index_cb(path=CODEBASE, pat="*.py"):
    results = []
    for f in g.glob(f"{path}/**/{pat}", recursive=True):
        if any(x in f for x in ["__pycache__", "target", "node_modules", ".git"]):
            continue
        r = (
            parse_py(f)
            if f.endswith(".py")
            else parse_rs(f)
            if f.endswith(".rs")
            else None
        )
        if r and "error" not in r:
            results.append(r)
    return {"files": len(results), "sample": results[:20]}


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "code_parse",
                        "description": "Parse code structure",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"filepath": {"type": "string"}},
                            "required": ["filepath"],
                        },
                    },
                    {
                        "name": "code_compile",
                        "description": "Compile Rust snippet",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"source": {"type": "string"}},
                            "required": ["source"],
                        },
                    },
                    {
                        "name": "code_index",
                        "description": "Index codebase",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string"},
                                "pattern": {"type": "string"},
                            },
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "code_parse":
            fp = a["filepath"]
            r = parse_py(fp) if fp.endswith(".py") else parse_rs(fp)
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(r, indent=2)}]
                },
            }
        elif t == "code_compile":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(rustc_check(a["source"]), indent=2),
                        }
                    ]
                },
            }
        elif t == "code_index":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                index_cb(
                                    a.get("path", CODEBASE), a.get("pattern", "*.py")
                                ),
                                indent=2,
                            ),
                        }
                    ]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            resp = handle(req)
            sys.stdout.write(json.dumps(resp) + "\n")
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
