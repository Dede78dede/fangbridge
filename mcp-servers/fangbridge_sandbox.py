# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Sandbox — workspace runner (NON isolato, F1-09).

Esegue codice con i privilegi dell'utente in una temp dir; subprocess+tempdir
NON e' un confine di sicurezza. Limiti applicati: timeout con kill del process
group, output cap, TTL delle sandbox. Codice non fidato va disabilitato."""

import json
import os
import shutil
import sys
import tempfile
import time

from fangbridge_proc import run_bounded
from fangbridge_rate_limiter import rate_check

SANDBOX_DIR = os.path.expanduser("~/.deepseek/data/sandboxes")
os.makedirs(SANDBOX_DIR, exist_ok=True)
MAX_SANDBOXES = 20
TTL_SECONDS = 3600

_sandboxes: dict = {}


def _cleanup_old():
    now = time.time()
    dead = [k for k, v in _sandboxes.items() if now - v["created"] > TTL_SECONDS]
    for k in dead:
        shutil.rmtree(_sandboxes[k]["path"], ignore_errors=True)
        del _sandboxes[k]
    # Also clean old dirs
    for d in os.listdir(SANDBOX_DIR):
        dpath = os.path.join(SANDBOX_DIR, d)
        if os.path.isdir(dpath):
            try:
                if time.time() - os.path.getctime(dpath) > TTL_SECONDS * 2:
                    shutil.rmtree(dpath, ignore_errors=True)
            except Exception:
                pass


def create_sandbox(name=None):
    _cleanup_old()
    if len(_sandboxes) >= MAX_SANDBOXES:
        return {"error": f"Max {MAX_SANDBOXES} sandboxes reached"}
    sid = name or f"sandbox_{int(time.time())}"
    path = tempfile.mkdtemp(prefix=f"{sid}_", dir=SANDBOX_DIR)
    _sandboxes[sid] = {"path": path, "created": time.time(), "runs": 0}
    return {"id": sid, "path": path, "created": _sandboxes[sid]["created"]}


def execute(sandbox_id, code, language="python", timeout=30):
    if sandbox_id not in _sandboxes:
        return {
            "error": f"Sandbox {sandbox_id} not found",
            "hint": "Create with sandbox_create first",
        }
    path = _sandboxes[sandbox_id]["path"]
    _sandboxes[sandbox_id]["runs"] += 1

    # Write code to file
    ext = {"python": ".py", "bash": ".sh", "javascript": ".js"}.get(language, ".txt")
    code_file = os.path.join(path, f"code{ext}")
    with open(code_file, "w") as f:
        f.write(code)

    # Execute
    cmds = {
        "python": ["python3", code_file],
        "bash": ["bash", code_file],
        "javascript": ["node", code_file],
    }
    cmd = cmds.get(language, ["python3", code_file])

    r = run_bounded(cmd, timeout=timeout, cwd=path)
    if r["timed_out"]:
        return {
            "error": f"Timeout after {timeout}s (process group killed)",
            "stdout": "",
            "stderr": "",
            "returncode": r["returncode"],
            "language": language,
        }
    return {
        "stdout": r["stdout"][:5000],
        "stderr": r["stderr"][:2000],
        "returncode": r["returncode"],
        "language": language,
        "timeout_sec": timeout,
    }


def destroy_sandbox(sandbox_id):
    if sandbox_id in _sandboxes:
        shutil.rmtree(_sandboxes[sandbox_id]["path"], ignore_errors=True)
        del _sandboxes[sandbox_id]
    return {"destroyed": sandbox_id}


def sandbox_list():
    return [
        {"id": k, "runs": v["runs"], "age_s": round(time.time() - v["created"])}
        for k, v in _sandboxes.items()
    ]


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
                        "name": "sandbox_create",
                        "description": "Create a temp workspace directory (NOT a security boundary)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"name": {"type": "string"}},
                        },
                    },
                    {
                        "name": "sandbox_execute",
                        "description": "Execute code in sandbox (python/bash/js)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "code": {"type": "string"},
                                "language": {"type": "string"},
                                "timeout": {"type": "integer"},
                            },
                            "required": ["id", "code"],
                        },
                    },
                    {
                        "name": "sandbox_destroy",
                        "description": "Destroy sandbox and clean up",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"id": {"type": "string"}},
                            "required": ["id"],
                        },
                    },
                    {
                        "name": "sandbox_list",
                        "description": "List active sandboxes",
                        "inputSchema": {"type": "object"},
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "sandbox_create":
            r = create_sandbox(a.get("name"))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "sandbox_execute":
            r = execute(
                a["id"], a["code"], a.get("language", "python"), a.get("timeout", 30)
            )
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "sandbox_destroy":
            r = destroy_sandbox(a["id"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "sandbox_list":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(sandbox_list())}]
                },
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
