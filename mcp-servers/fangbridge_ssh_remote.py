# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Remote SSH MCP — Execute commands on remote machines via SSH.
Inspired by Claw (opsyhq/claw). Zero deps, Python stdlib only.
Exposes 8 tools: bash, read, write, grep, glob, ls, rm, edit.
"""

import json
import os
import re
import shlex
import subprocess
import sys

from fangbridge_rate_limiter import rate_check

SSH_HOST = os.environ.get("SSH_HOST", "localhost")
SSH_USER = os.environ.get("SSH_USER", "utente")
SSH_PORT = os.environ.get("SSH_PORT", "22")
SSH_KEY = os.environ.get("SSH_KEY", os.path.expanduser("~/.ssh/id_rsa"))

# Fase240: env validato (option-injection), accept-new, timeout clamp,
# argomenti remoti sempre shlex.quote (ssh_bash resta shell dichiarata).
_HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,252}$")
_USER_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _ssh_target_ok() -> bool:
    return (bool(_HOST_RE.match(SSH_HOST or ""))
            and bool(_USER_RE.match(SSH_USER or ""))
            and SSH_PORT.isdigit() and 1 <= int(SSH_PORT) <= 65535)


def ssh(cmd, timeout=30):
    """Execute command via SSH. Returns (stdout, stderr, returncode)."""
    if not _ssh_target_ok():
        return "", "SSH_HOST/SSH_USER/SSH_PORT non validi", -1
    try:
        timeout = max(1, min(int(timeout), 300))
    except (TypeError, ValueError):
        timeout = 30
    ssh_cmd = [
        "ssh",
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=5",
        "-p", SSH_PORT,
    ]
    if SSH_KEY and os.path.exists(os.path.expanduser(SSH_KEY)):
        ssh_cmd += ["-i", os.path.expanduser(SSH_KEY),
                    "-o", "IdentitiesOnly=yes"]
    ssh_cmd += [f"{SSH_USER}@{SSH_HOST}", cmd]
    try:
        r = subprocess.run(ssh_cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        return "", "timeout", -1
    except Exception as e:
        return "", str(e), -1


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
                        "name": "ssh_bash",
                        "description": "Execute shell command on remote host",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"cmd": {"type": "string"}},
                            "required": ["cmd"],
                        },
                    },
                    {
                        "name": "ssh_read",
                        "description": "Read file on remote host",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"path": {"type": "string"}},
                            "required": ["path"],
                        },
                    },
                    {
                        "name": "ssh_write",
                        "description": "Write file on remote host",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string"},
                                "content": {"type": "string"},
                            },
                            "required": ["path", "content"],
                        },
                    },
                    {
                        "name": "ssh_grep",
                        "description": "Grep on remote host",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "pattern": {"type": "string"},
                                "path": {"type": "string"},
                            },
                            "required": ["pattern", "path"],
                        },
                    },
                    {
                        "name": "ssh_ls",
                        "description": "List directory on remote host",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"path": {"type": "string"}},
                        },
                    },
                    {
                        "name": "ssh_rm",
                        "description": "Remove file on remote host",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"path": {"type": "string"}},
                            "required": ["path"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "ssh_bash":
            out, err, rc = ssh(a["cmd"], a.get("timeout", 30))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"stdout": out[:2000], "stderr": err[:500], "code": rc}
                            ),
                        }
                    ]
                },
            }
        elif t == "ssh_read":
            out, err, rc = ssh(f"cat -- {shlex.quote(str(a['path']))}")
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"content": out[:5000], "error": err}),
                        }
                    ]
                },
            }
        elif t == "ssh_write":
            import base64

            b64 = base64.b64encode(a["content"].encode()).decode()
            out, err, rc = ssh(f"printf %s {shlex.quote(b64)} | base64 -d > "
                           f"{shlex.quote(str(a['path']))} && echo OK")
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"written": "OK" in out, "error": err}),
                        }
                    ]
                },
            }
        elif t == "ssh_grep":
            out, err, rc = ssh(f"grep -n -- {shlex.quote(str(a['pattern']))} "
                           f"{shlex.quote(str(a['path']))} 2>&1 | head -50")
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps({"matches": out[:3000]})}
                    ]
                },
            }
        elif t == "ssh_ls":
            path = a.get("path", ".")
            out, err, rc = ssh(f"ls -la -- {shlex.quote(str(path))} 2>&1 | head -100")
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps({"listing": out[:3000]})}
                    ]
                },
            }
        elif t == "ssh_rm":
            out, err, rc = ssh(f"rm -f -- {shlex.quote(str(a['path']))} 2>&1 && echo REMOVED")
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"removed": "REMOVED" in out}),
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
