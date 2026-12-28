# mypy: ignore-errors
#!/usr/bin/env python3
"""Claw D-Bus Bridge — Listen for D-Bus signals and forward to MCP tools.

Complements the Rust 0claw bridge with Python-based D-Bus event handling.
"""

import json
import queue
import subprocess

_event_queue = queue.Queue()
_listening = False


def dbus_listen(interface: str = "", duration_s: int = 5) -> list:
    """Listen for D-Bus signals for a duration."""
    try:
        cmd = f"timeout {duration_s} dbus-monitor --session 2>/dev/null | head -20"
        if interface:
            cmd = f"timeout {duration_s} dbus-monitor --session \"interface='{interface}'\" 2>/dev/null | head -20"
        r = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=duration_s + 5
        )
        lines = [l.strip() for l in r.stdout.split("\n") if l.strip()]
        return {
            "interface": interface,
            "duration_s": duration_s,
            "events": len(lines),
            "sample": lines[:10],
        }
    except Exception as e:
        return {"error": str(e)}


def dbus_send(
    destination: str, path: str, interface: str, method: str, args: str = ""
) -> dict:
    """Send a D-Bus method call."""
    try:
        cmd = f"dbus-send --session --dest={destination} --print-reply {path} {interface}.{method}"
        if args:
            cmd += f" {args}"
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
        return {"sent": r.returncode == 0, "reply": r.stdout[:1000]}
    except Exception as e:
        return {"error": str(e)}


def dbus_list_services() -> list:
    """List available D-Bus services."""
    try:
        r = subprocess.run(
            "dbus-send --session --dest=org.freedesktop.DBus --type=method_call --print-reply /org/freedesktop/DBus org.freedesktop.DBus.ListNames",
            shell=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return {"services": r.stdout[:2000]}
    except Exception:
        return {"error": "dbus not available"}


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
                        "name": "dbus_listen",
                        "description": "Listen for D-Bus signals",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "interface": {"type": "string"},
                                "duration_s": {"type": "integer"},
                            },
                        },
                    },
                    {
                        "name": "dbus_send",
                        "description": "Send D-Bus method call",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "destination": {"type": "string"},
                                "path": {"type": "string"},
                                "interface": {"type": "string"},
                                "method": {"type": "string"},
                                "args": {"type": "string"},
                            },
                            "required": ["destination", "path", "interface", "method"],
                        },
                    },
                    {
                        "name": "dbus_services",
                        "description": "List D-Bus services",
                        "inputSchema": {"type": "object"},
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "dbus_listen":
            r = dbus_listen(a.get("interface", ""), a.get("duration_s", 5))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "dbus_send":
            r = dbus_send(
                a["destination"],
                a["path"],
                a["interface"],
                a["method"],
                a.get("args", ""),
            )
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "dbus_services":
            r = dbus_list_services()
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
