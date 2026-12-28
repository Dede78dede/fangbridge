# mypy: ignore-errors
#!/usr/bin/env python3
"""Claw SSH — Remote execution on any SSH host via MCP.

Usage:
  claw_ssh host command       # Execute command on remote host
  claw_ssh host upload src dst # Upload file via scp
  claw_ssh host download src dst # Download file via scp
"""

import json
import subprocess

SSH_TIMEOUT = 30


def ssh_exec(host: str, command: str) -> dict:
    """Execute command on remote host via SSH."""
    try:
        r = subprocess.run(
            [
                "ssh",
                "-o",
                "StrictHostKeyChecking=no",
                "-o",
                "ConnectTimeout=10",
                host,
                command,
            ],
            capture_output=True,
            text=True,
            timeout=SSH_TIMEOUT,
        )
        return {
            "host": host,
            "command": command,
            "exit_code": r.returncode,
            "stdout": r.stdout[-5000:],
            "stderr": r.stderr[-2000:],
        }
    except subprocess.TimeoutExpired:
        return {"host": host, "error": "SSH timeout"}
    except FileNotFoundError:
        return {"host": host, "error": "ssh command not found"}
    except Exception as e:
        return {"host": host, "error": str(e)}


def scp_upload(host: str, local_path: str, remote_path: str) -> dict:
    """Upload file via scp."""
    try:
        r = subprocess.run(
            [
                "scp",
                "-o",
                "StrictHostKeyChecking=no",
                local_path,
                f"{host}:{remote_path}",
            ],
            capture_output=True,
            text=True,
            timeout=SSH_TIMEOUT,
        )
        return {"uploaded": r.returncode == 0, "host": host, "remote_path": remote_path}
    except Exception as e:
        return {"error": str(e)}


def scp_download(host: str, remote_path: str, local_path: str) -> dict:
    """Download file via scp."""
    try:
        r = subprocess.run(
            [
                "scp",
                "-o",
                "StrictHostKeyChecking=no",
                f"{host}:{remote_path}",
                local_path,
            ],
            capture_output=True,
            text=True,
            timeout=SSH_TIMEOUT,
        )
        return {"downloaded": r.returncode == 0, "host": host, "local_path": local_path}
    except Exception as e:
        return {"error": str(e)}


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
                        "name": "ssh_exec",
                        "description": "Execute command on remote SSH host",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "host": {"type": "string"},
                                "command": {"type": "string"},
                            },
                            "required": ["host", "command"],
                        },
                    },
                    {
                        "name": "ssh_upload",
                        "description": "Upload file via SCP",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "host": {"type": "string"},
                                "local_path": {"type": "string"},
                                "remote_path": {"type": "string"},
                            },
                            "required": ["host", "local_path", "remote_path"],
                        },
                    },
                    {
                        "name": "ssh_download",
                        "description": "Download file via SCP",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "host": {"type": "string"},
                                "remote_path": {"type": "string"},
                                "local_path": {"type": "string"},
                            },
                            "required": ["host", "remote_path", "local_path"],
                        },
                    },
                    {
                        "name": "ssh_health",
                        "description": "Test SSH connectivity",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"host": {"type": "string"}},
                            "required": ["host"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "ssh_exec":
            r = ssh_exec(a["host"], a["command"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "ssh_upload":
            r = scp_upload(a["host"], a["local_path"], a["remote_path"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "ssh_download":
            r = scp_download(a["host"], a["remote_path"], a["local_path"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "ssh_health":
            r = ssh_exec(a["host"], "echo OK")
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


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
