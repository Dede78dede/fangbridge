# mypy: ignore-errors
#!/usr/bin/env python3
"""Claw D-Bus Bridge — session bus only, argv-only, validated names.

Batch A hardening (Fase252): no shell anywhere; interface, destination,
object path and member are validated against D-Bus naming rules before
any subprocess; dbus-send arguments are a typed list (``type:value``),
never a free-form string appended to a shell command.
"""

import json
import re
import subprocess

_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+$")
_UNIQUE_RE = re.compile(r"^:[0-9]+\.[0-9]+$")
_MEMBER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_PATH_RE = re.compile(r"^/$|^(/[A-Za-z0-9_]+)+$")
_ARG_RE = re.compile(
    r"^(string|int16|uint16|int32|uint32|int64|uint64|double|boolean|"
    r"byte|objpath|signature|variant):[^\x00-\x1f\x7f]{1,1000}$"
)


def _valid_name(value, *, allow_unique=False):
    return isinstance(value, str) and len(value) <= 255 and (
        bool(_NAME_RE.match(value))
        or (allow_unique and bool(_UNIQUE_RE.match(value)))
    )


def _valid_member(value):
    return isinstance(value, str) and len(value) <= 255 and bool(
        _MEMBER_RE.match(value)
    )


def _valid_path(value):
    return isinstance(value, str) and len(value) <= 1024 and bool(
        _PATH_RE.match(value)
    )


def _valid_args(args):
    return (
        isinstance(args, list)
        and len(args) <= 32
        and all(isinstance(a, str) and _ARG_RE.match(a) for a in args)
    )


def dbus_listen(interface: str = "", duration_s: int = 5) -> dict:
    """Listen for session-bus signals for a bounded duration."""
    if interface and not _valid_name(interface):
        return {"error": "invalid interface"}
    if isinstance(duration_s, bool) or not isinstance(duration_s, int):
        return {"error": "invalid duration_s"}
    duration_s = max(1, min(duration_s, 30))
    argv = ["timeout", str(duration_s), "dbus-monitor", "--session"]
    if interface:
        argv.append(f"interface='{interface}'")
    try:
        r = subprocess.run(
            argv, capture_output=True, text=True, timeout=duration_s + 5
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)}
    lines = [line.strip() for line in r.stdout.splitlines() if line.strip()]
    return {
        "interface": interface,
        "duration_s": duration_s,
        "events": len(lines[:20]),
        "sample": lines[:10],
    }


def dbus_send(destination, path, interface, method, args=None) -> dict:
    """Send a session-bus method call with typed list arguments."""
    if args is None:
        args = []
    if not _valid_name(destination, allow_unique=True):
        return {"error": "invalid destination"}
    if not _valid_path(path):
        return {"error": "invalid path"}
    if not _valid_name(interface):
        return {"error": "invalid interface"}
    if not _valid_member(method):
        return {"error": "invalid method"}
    if not _valid_args(args):
        return {"error": "invalid args: expected list of type:value strings"}
    argv = [
        "dbus-send", "--session", f"--dest={destination}",
        "--print-reply", path, f"{interface}.{method}", *args,
    ]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)}
    return {"sent": r.returncode == 0, "reply": r.stdout[:1000]}


def dbus_list_services() -> dict:
    """List available session-bus services."""
    argv = [
        "dbus-send", "--session", "--dest=org.freedesktop.DBus",
        "--type=method_call", "--print-reply", "/org/freedesktop/DBus",
        "org.freedesktop.DBus.ListNames",
    ]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return {"error": "dbus not available"}
    return {"services": r.stdout[:2000]}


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
                        "description": "Listen for session-bus signals",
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
                        "description": "Send session-bus method call",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "destination": {"type": "string"},
                                "path": {"type": "string"},
                                "interface": {"type": "string"},
                                "method": {"type": "string"},
                                "args": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "description": "typed dbus-send args, e.g. string:hello",
                                },
                            },
                            "required": ["destination", "path", "interface", "method"],
                        },
                    },
                    {
                        "name": "dbus_services",
                        "description": "List session-bus services",
                        "inputSchema": {"type": "object"},
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if not isinstance(a, dict):
            a = {}
        if t == "dbus_listen":
            r = dbus_listen(a.get("interface", ""), a.get("duration_s", 5))
        elif t == "dbus_send":
            r = dbus_send(
                a.get("destination", ""), a.get("path", ""),
                a.get("interface", ""), a.get("method", ""),
                a.get("args", []),
            )
        elif t == "dbus_services":
            r = dbus_list_services()
        else:
            return {
                "jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": "Not found"},
            }
        return {
            "jsonrpc": "2.0", "id": rid,
            "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
        }
    return {
        "jsonrpc": "2.0", "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
