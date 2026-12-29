#!/usr/bin/env python3
"""FangBridge OS Bridge MCP — Ubuntu integration tools for TUI.

Batch B hardening (Fase253): zero shell anywhere. Every external
command is a fixed argv list; service/unit names, limits, icon and
urgency are validated or clamped before any subprocess runs.
``restart`` is restricted to user units named ``fangbridge-*``
(``.service`` suffix optional); ``status``/journal accept any
syntactically valid unit name (read-only). UFW/AppArmor status run
unprivileged: this module never escalates and embeds no password;
when the tool needs root it reports that instead of escalating.
Network status, backup, notifications, services, events, history.
"""

import json
import os
import re
import subprocess
import sys
from collections import deque
from pathlib import Path
from typing import Any

LOGS = Path(os.path.expanduser("~/.deepseek/logs"))
_UNIT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_@.:-]{0,127}$")
_RESTART_RE = re.compile(
    r"^fangbridge-[a-z0-9][a-z0-9_-]*(\.service)?$")
_IFACE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$")
_ICON_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
_URGENCIES = ("low", "normal", "critical")
_EVENT_LOGS = ("network-dispatcher", "sleep", "udev-backup")


def _run(argv: list[str], timeout: int = 10) -> subprocess.CompletedProcess[str] | None:
    """Run a fixed argv list (never a shell); None on spawn/timeout error."""
    try:
        return subprocess.run(
            argv, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def _out(argv: list[str], timeout: int = 10) -> str:
    result = _run(argv, timeout)
    if result is None:
        return "(error)"
    return result.stdout.strip()


def _clamp_limit(value: Any, default: int, maximum: int) -> int:
    """Clamp a caller limit to 1..maximum; invalid input -> default.

    Strings of digits are accepted (MCP clients sometimes send them);
    anything else (``"5; rm"``, floats, bools, None) falls back to the
    default instead of reaching a command line.
    """
    if isinstance(value, bool):
        return default
    if isinstance(value, str) and value.isdigit():
        value = int(value)
    if not isinstance(value, int):
        return default
    return max(1, min(value, maximum))


def _valid_unit(value: Any) -> bool:
    return (isinstance(value, str) and bool(_UNIT_RE.match(value))
            and ".." not in value)


def _tail_lines(path: Path, limit: int) -> list[str]:
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            return [line.rstrip("\n") for line in deque(handle, maxlen=limit)]
    except OSError:
        return []


def network_status() -> dict[str, Any]:
    ping = _run(["ping", "-c1", "-W1", "1.1.1.1"], timeout=5)
    online = ping is not None and ping.returncode == 0
    iface = ""
    route = _out(["ip", "route", "get", "1.1.1.1"], timeout=5)
    tokens = route.split()
    if "dev" in tokens:
        candidate = tokens[tokens.index("dev") + 1] if (
            tokens.index("dev") + 1 < len(tokens)) else ""
        if _IFACE_RE.match(candidate):
            iface = candidate
    ip = "N/A"
    if iface:
        addr = _out(["ip", "-br", "a", "show", iface], timeout=5)
        fields = addr.split()
        if len(fields) >= 3:
            ip = fields[2].split("/")[0]
    events = _tail_lines(LOGS / "network-dispatcher.log", 5)
    dns = []
    try:
        for line in Path("/etc/resolv.conf").read_text(
                encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "nameserver":
                dns.append(parts[1])
    except OSError:
        pass
    return {
        "online": online,
        "interface": iface or "unknown",
        "ip": ip,
        "last_event": events[-1] if events else "none",
        "dns": " ".join(dns),
    }


def backup_trigger() -> dict[str, Any]:
    script = Path(os.path.expanduser(
        "~/.deepseek/mcp-servers/github_backup.py"))
    if not script.is_file():
        return {"triggered": False, "result": "backup script not found"}
    result = _run([sys.executable, str(script)], timeout=60)
    if result is None:
        return {"triggered": False, "result": "(error)"}
    notify("FangBridge", "✅ Backup manuale completato")
    output = (result.stdout or result.stderr).strip()
    return {"triggered": result.returncode == 0, "result": output[:150]}


def notify(title: Any, body: Any, icon: Any = "dialog-information",
           urgency: Any = "normal") -> bool:
    if not isinstance(title, str) or not isinstance(body, str):
        return False
    if not isinstance(icon, str) or not _ICON_RE.match(icon):
        return False
    if urgency not in _URGENCIES:
        return False
    env = dict(os.environ)
    env.setdefault("DISPLAY", ":0")
    env.setdefault(
        "DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{os.getuid()}/bus")
    try:
        result = subprocess.run(
            ["notify-send", "-i", icon, "-u", urgency, "--",
             title[:200], body[:1000]],
            env=env, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def service_manage(action: Any = "status",
                   service: Any = "fangbridge-gateway") -> dict[str, Any]:
    if action == "list":
        listing = _out(
            ["systemctl", "--user", "list-unit-files", "fangbridge-*",
             "--no-pager", "--no-legend"], timeout=10)
        services = []
        for line in listing.splitlines():
            fields = line.split()
            if len(fields) >= 2 and fields[0].startswith("fangbridge-"):
                services.append({"name": fields[0], "state": fields[1]})
        return {"services": services}
    if action not in ("status", "restart"):
        return {"error": "unknown action"}
    if not _valid_unit(service):
        return {"error": "invalid service name"}
    if action == "status":
        result = _run(
            ["systemctl", "--user", "is-active", service], timeout=10)
        status = (result.stdout.strip()
                  if result is not None and result.stdout.strip()
                  else "inactive")
        return {"service": service, "status": status}
    # restart: only this project's own user units, nothing else.
    if not _RESTART_RE.match(service):
        return {"error": "restart allowed only for fangbridge-* user units"}
    result = _run(["systemctl", "--user", "restart", service], timeout=30)
    if result is None:
        return {"service": service, "action": "restart", "result": "(error)"}
    output = (result.stdout or result.stderr).strip()
    return {"service": service, "action": "restart",
            "result": output, "ok": result.returncode == 0}


def system_events(limit: Any = 20) -> list[dict[str, str]]:
    count = _clamp_limit(limit, default=20, maximum=100)
    events: list[dict[str, str]] = []
    for log_type in _EVENT_LOGS:
        for line in _tail_lines(LOGS / f"{log_type}.log", count):
            if line.strip():
                events.append({"source": log_type, "event": line.strip()})
    return sorted(events, key=lambda x: x["event"], reverse=True)[:count]


def connection_history() -> dict[str, Any]:
    lines = [line for line in _tail_lines(
        LOGS / "network-dispatcher.log", 1000) if "[fangbridge]" in line]
    history = lines[-10:]
    return {"history": history, "total": len(history)}


def pro_status() -> dict[str, Any]:
    """Ubuntu Pro status: Livepatch, ESM, entitlements."""
    result = _run(["pro", "status", "--format", "json"], timeout=20)
    out = result.stdout.strip() if result is not None else ""
    if not out:
        plain = _run(["pro", "status"], timeout=20)
        text = plain.stdout.strip() if plain is not None else ""
        if not text:
            return {"ubuntu_pro": "pro CLI non disponibile o non attivato",
                    "raw": ""}
        return {"ubuntu_pro": "\n".join(text.splitlines()[:25])[:2000]}
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return {"ubuntu_pro": out[:2000]}
    if not isinstance(data, dict):
        return {"ubuntu_pro": out[:2000]}
    subscription = data.get("subscription")
    services = data.get("services")
    return {
        "attached": bool(data.get("attached", False)),
        "account": data.get("account_name", "N/A"),
        "subscription": (subscription.get("name", "N/A")
                         if isinstance(subscription, dict) else "N/A"),
        "services": [
            {"name": s.get("name"), "status": s.get("status"),
             "status_message": s.get(
                 "status_details", s.get("status_message", ""))}
            for s in services if isinstance(s, dict)
        ] if isinstance(services, list) else [],
        "_schema_experimental": True,
    }


def journalctl_logs(service: Any = None, limit: Any = 50) -> dict[str, Any]:
    """Log di sistema journalctl, filtro servizio opzionale."""
    count = _clamp_limit(limit, default=50, maximum=200)
    if service is not None:
        if not _valid_unit(service):
            return {"error": "invalid service name"}
        result = _run(
            ["journalctl", "--user", "-u", service, "-n", str(count),
             "--no-pager"], timeout=15)
        if result is None or (result.returncode != 0
                              and not result.stdout.strip()):
            result = _run(
                ["journalctl", "-u", service, "-n", str(count),
                 "--no-pager"], timeout=15)
        logs = result.stdout.strip() if result is not None else "(error)"
        return {"service": service, "logs": logs[:3000]}
    result = _run(
        ["journalctl", "-n", str(count), "--no-pager"], timeout=15)
    logs = result.stdout.strip() if result is not None else "(error)"
    return {"service": "all", "logs": logs[:3000]}


def ufw_status() -> dict[str, Any]:
    """Stato firewall UFW (unprivileged; never escalates)."""
    result = _run(["ufw", "status", "verbose"], timeout=10)
    if result is None:
        return {"ufw": "(error)"}
    output = (result.stdout or result.stderr).strip()
    if result.returncode != 0:
        return {"ufw": "privilegi operatore richiesti; "
                       "nessuna escalation da questo modulo",
                "detail": output[:200]}
    return {"ufw": output[:1000]}


def apparmor_status() -> dict[str, Any]:
    """Stato profili AppArmor (unprivileged; never escalates)."""
    result = _run(["aa-status"], timeout=10)
    if result is None:
        return {"apparmor": "(error)"}
    output = (result.stdout or result.stderr).strip()
    lines = "\n".join(output.splitlines()[:30])
    if result.returncode != 0:
        return {"apparmor": lines[:1500],
                "note": "dettaglio profili richiede privilegi operatore; "
                        "nessuna escalation da questo modulo"}
    return {"apparmor": lines[:1500]}


_TOOLS: list[dict[str, Any]] = [
    {"name": "os_network_status",
     "description": "Current network status (online, IP, DNS, last event)",
     "inputSchema": {"type": "object"}},
    {"name": "os_backup_trigger",
     "description": "Trigger immediate backup to GitHub",
     "inputSchema": {"type": "object"}},
    {"name": "os_notify",
     "description": "Send desktop notification",
     "inputSchema": {"type": "object",
                     "properties": {"title": {"type": "string"},
                                    "body": {"type": "string"}},
                     "required": ["title", "body"]}},
    {"name": "os_service",
     "description": "Manage services (status/restart/list); restart "
                    "only for fangbridge-* user units",
     "inputSchema": {"type": "object",
                     "properties": {
                         "action": {"type": "string",
                                    "enum": ["status", "restart", "list"]},
                         "service": {"type": "string",
                                     "pattern": "^[A-Za-z0-9][A-Za-z0-9_@.:-]*$"}},
                     "required": ["action"]}},
    {"name": "os_events",
     "description": "Recent system events (network, sleep, udev)",
     "inputSchema": {"type": "object",
                     "properties": {"limit": {"type": "integer",
                                              "minimum": 1, "maximum": 100}}}},
    {"name": "os_history",
     "description": "Network connection up/down history",
     "inputSchema": {"type": "object"}},
    {"name": "os_pro_status",
     "description": "Ubuntu Pro status: Livepatch, ESM, entitlements",
     "inputSchema": {"type": "object"}},
    {"name": "os_journalctl",
     "description": "System journal logs, optional service filter",
     "inputSchema": {"type": "object",
                     "properties": {
                         "service": {"type": "string",
                                     "pattern": "^[A-Za-z0-9][A-Za-z0-9_@.:-]*$"},
                         "limit": {"type": "integer",
                                   "minimum": 1, "maximum": 200}}}},
    {"name": "os_ufw_status",
     "description": "Firewall UFW status (unprivileged)",
     "inputSchema": {"type": "object"}},
    {"name": "os_apparmor_status",
     "description": "AppArmor security profiles status (unprivileged)",
     "inputSchema": {"type": "object"}},
]


def handle(req: dict[str, Any]) -> dict[str, Any]:
    method = req.get("method", "")
    rid = req.get("id", 0)
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": _TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        if not isinstance(params, dict):
            params = {}
        tool = params.get("name", "")
        args = params.get("arguments", {})
        if not isinstance(args, dict):
            args = {}
        result: Any
        if tool == "os_network_status":
            result = network_status()
        elif tool == "os_backup_trigger":
            result = backup_trigger()
        elif tool == "os_notify":
            result = {"sent": notify(args.get("title", ""),
                                     args.get("body", ""))}
        elif tool == "os_service":
            result = service_manage(args.get("action", "status"),
                                    args.get("service", "fangbridge-gateway"))
        elif tool == "os_events":
            result = system_events(args.get("limit", 20))
        elif tool == "os_history":
            result = connection_history()
        elif tool == "os_pro_status":
            result = pro_status()
        elif tool == "os_journalctl":
            result = journalctl_logs(args.get("service"),
                                     args.get("limit", 50))
        elif tool == "os_ufw_status":
            result = ufw_status()
        elif tool == "os_apparmor_status":
            result = apparmor_status()
        else:
            return {"jsonrpc": "2.0", "id": rid,
                    "error": {"code": -32601, "message": "Not found"}}
        return {"jsonrpc": "2.0", "id": rid,
                "result": {"content": [
                    {"type": "text", "text": json.dumps(result, indent=2)}]}}
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": "Not found"}}


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)  # type: ignore[no-untyped-call]
