# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge OS Bridge MCP — Ubuntu integration tools for TUI.
Network status, backup, notifications, services, events, history.
"""

import json
import os
import subprocess

LOGS = os.path.expanduser("~/.deepseek/logs")
BUS = "unix:path=/run/user/1000/bus"


def _run(cmd, timeout=10):
    try:
        return subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=timeout
        ).stdout.strip()
    except Exception:
        return "(error)"


def network_status():
    online = _run("ping -c1 -W1 1.1.1.1 >/dev/null 2>&1 && echo ONLINE || echo OFFLINE")
    iface = _run("ip route get 1.1.1.1 2>/dev/null | awk '{print $5; exit}'")
    ip = (
        _run(f"ip -br a show {iface} 2>/dev/null | awk '{{print $3}}'")
        if iface
        else "N/A"
    )
    disp = _run(f"tail -5 {LOGS}/network-dispatcher.log 2>/dev/null || echo 'none'")
    return {
        "online": online == "ONLINE",
        "interface": iface or "unknown",
        "ip": (ip or "N/A").split("/")[0],
        "last_event": disp.split("\n")[-1] if disp else "none",
        "dns": _run(
            "grep nameserver /etc/resolv.conf | awk '{print $2}' | tr '\n' ' '"
        ),
    }


def backup_trigger():
    r = _run(
        f"python3 {os.path.expanduser('~/.deepseek/mcp-servers/github_backup.py')} 2>&1"
    )
    notify("FangBridge", "✅ Backup manuale completato")
    return {"triggered": True, "result": r[:150]}


def notify(title, body, icon="dialog-information", urgency="normal"):
    try:
        subprocess.run(
            ["notify-send", "-i", icon, "-u", urgency, title, body],
            env={**os.environ, "DISPLAY": ":0", "DBUS_SESSION_BUS_ADDRESS": BUS},
            timeout=5,
        )
        return True
    except Exception:
        return False


def service_manage(action="status", service="fangbridge-gateway"):
    if action == "status":
        return {
            "service": service,
            "status": _run(
                f"systemctl --user is-active {service} 2>/dev/null || echo inactive"
            ),
        }
    elif action == "restart":
        return {
            "service": service,
            "action": "restart",
            "result": _run(f"systemctl --user restart {service} 2>&1"),
        }
    elif action == "list":
        units = _run(
            "systemctl --user list-unit-files fangbridge-* 2>/dev/null | grep fangbridge | awk '{print $1,$2}'"
        )
        return {
            "services": [
                {"name": l.split()[0], "state": l.split()[1]}
                for l in units.split("\n")
                if l
            ]
        }
    return {"error": "unknown action"}


def system_events(limit=20):
    events = []
    for log_type in ["network-dispatcher", "sleep", "udev-backup"]:
        f = f"{LOGS}/{log_type}.log"
        if os.path.exists(f):
            lines = _run(f"tail -{limit} {f} 2>/dev/null")
            for l in (lines or "").split("\n"):
                if l.strip():
                    events.append({"source": log_type, "event": l.strip()})
    return sorted(events, key=lambda x: x["event"], reverse=True)[:limit]


def connection_history():
    f = f"{LOGS}/network-dispatcher.log"
    if not os.path.exists(f):
        return {"history": []}
    lines = _run(f"grep -oP '\\[fangbridge\\].*' {f} | tail -10 2>/dev/null")
    return {
        "history": lines.split("\n") if lines and "error" not in lines else [],
        "total": len(lines.split("\n")) if lines else 0,
    }


def pro_status():
    """Ubuntu Pro status: Livepatch, ESM, entitlements."""
    out = _run("pro status --format json 2>/dev/null || pro status 2>&1 | head -25", 20)
    if not out or out == "(error)":
        return {
            "ubuntu_pro": "pro CLI non disponibile o non attivato",
            "raw": out[:300],
        }
    try:
        # Se il CLI risponde in JSON, restituisce lo stato strutturato
        data = json.loads(out)
        return {
            "attached": bool(data.get("attached", False)),
            "account": data.get("account_name", "N/A"),
            "subscription": data.get("subscription", {}).get("name", "N/A"),
            "services": [
                {
                    "name": s.get("name"),
                    "status": s.get("status"),
                    "status_message": s.get(
                        "status_details", s.get("status_message", "")
                    ),
                }
                for s in data.get("services", [])
            ],
            "_schema_experimental": True,
        }
    except json.JSONDecodeError:
        return {"ubuntu_pro": out[:2000]}


def journalctl_logs(service=None, limit=50):
    """Log di sistema journalctl, filtro servizio opzionale."""
    if service:
        cmd = (
            f"journalctl --user -u {service} -n {limit} --no-pager 2>/dev/null "
            f"|| journalctl -u {service} -n {limit} --no-pager 2>&1 | head -{limit}"
        )
    else:
        cmd = f"journalctl -n {limit} --no-pager 2>&1 | head -{limit}"
    return {"service": service or "all", "logs": _run(cmd, 15)[:3000]}


def ufw_status():
    """Stato firewall UFW."""
    out = _run("sudo -n ufw status verbose 2>&1 || echo 'sudo richiesto'", 10)
    return {"ufw": out[:1000]}


def apparmor_status():
    """Stato profili AppArmor."""
    out = _run("sudo -n aa-status 2>&1 | head -30 || echo 'sudo richiesto'", 10)
    return {"apparmor": out[:1500]}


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
                        "name": "os_network_status",
                        "description": "Current network status (online, IP, DNS, last event)",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "os_backup_trigger",
                        "description": "Trigger immediate backup to GitHub",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "os_notify",
                        "description": "Send desktop notification",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "body": {"type": "string"},
                            },
                            "required": ["title", "body"],
                        },
                    },
                    {
                        "name": "os_service",
                        "description": "Manage services (status/restart/list)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "action": {"type": "string"},
                                "service": {"type": "string"},
                            },
                            "required": ["action"],
                        },
                    },
                    {
                        "name": "os_events",
                        "description": "Recent system events (network, sleep, udev)",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "os_history",
                        "description": "Network connection up/down history",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "os_pro_status",
                        "description": "Ubuntu Pro status: Livepatch, ESM, entitlements",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "os_journalctl",
                        "description": "System journal logs, optional service filter",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "service": {"type": "string"},
                                "limit": {"type": "integer"},
                            },
                        },
                    },
                    {
                        "name": "os_ufw_status",
                        "description": "Firewall UFW status",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "os_apparmor_status",
                        "description": "AppArmor security profiles status",
                        "inputSchema": {"type": "object"},
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "os_network_status":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(network_status(), indent=2)}
                    ]
                },
            }
        elif t == "os_backup_trigger":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(backup_trigger())}]
                },
            }
        elif t == "os_notify":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"sent": notify(a.get("title", ""), a.get("body", ""))}
                            ),
                        }
                    ]
                },
            }
        elif t == "os_service":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                service_manage(
                                    a.get("action", "status"),
                                    a.get("service", "fangbridge-gateway"),
                                )
                            ),
                        }
                    ]
                },
            }
        elif t == "os_events":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(system_events(), indent=2)}
                    ]
                },
            }
        elif t == "os_history":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(connection_history(), indent=2),
                        }
                    ]
                },
            }
        elif t == "os_pro_status":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(pro_status(), indent=2)}
                    ]
                },
            }
        elif t == "os_journalctl":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                journalctl_logs(a.get("service"), a.get("limit", 50))
                            ),
                        }
                    ]
                },
            }
        elif t == "os_ufw_status":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(ufw_status(), indent=2)}
                    ]
                },
            }
        elif t == "os_apparmor_status":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(apparmor_status(), indent=2),
                        }
                    ]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
