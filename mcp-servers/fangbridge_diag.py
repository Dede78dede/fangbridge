#!/usr/bin/env python3
"""FangBridge Diagnostic Agent.

Batch B hardening (Fase253): zero shell anywhere. Every probe is a
fixed argv list or a direct read of a fixed system file (/proc,
/etc/resolv.conf, the MCP catalog); no caller input reaches a
command line at all — the tools take no arguments. Suggestions are
advice text only and never propose privilege escalation.
Non serve un LLM locale — diagnosi istantanea, 0 RAM, risultati precisi.
Quando la rete è offline, esegue check locali e suggerisce fix.
"""

import json
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


def run(argv: list[str], timeout: int = 5) -> str:
    """Run one fixed argv list (never a shell) and return its output."""
    try:
        result = subprocess.run(
            argv, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "(timeout)"
    except OSError as exc:
        return f"(error: {type(exc).__name__})"
    return result.stdout.strip() or result.stderr.strip() or "(empty)"


def _read(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _ping(host: str) -> str:
    output = run(["ping", "-c1", "-W2", host])
    if "1 received" in output:
        return "1 received"
    if "0 received" in output:
        return "0 received"
    return output.splitlines()[-1] if output else "(empty)"


def net_diag() -> dict[str, Any]:
    """Network diagnostic — works offline."""
    interfaces = run(["ip", "-br", "addr"])
    if interfaces.startswith("(error") or interfaces == "(empty)":
        lines = [line for line in run(["ifconfig"]).splitlines()
                 if line[:1].isalpha() or "inet " in line]
        interfaces = "\n".join(lines) or interfaces
    dns = "\n".join(line for line in _read("/etc/resolv.conf").splitlines()
                    if "nameserver" in line) or "(empty)"
    gateway = next((line for line in run(["ip", "route"]).splitlines()
                    if line.startswith("default")), "(empty)")
    ping_external = _ping("1.1.1.1")
    return {
        "hostname": socket.gethostname(),
        "interfaces": interfaces,
        "dns": dns,
        "gateway": gateway,
        "ping_self": _ping("127.0.0.1"),
        "ping_1_1_1_1": ping_external,
        "connectivity": "OFFLINE" if ping_external == "0 received"
                        else "ONLINE",
        "networkmanager": run(
            ["systemctl", "is-active", "NetworkManager.service"]) or "unknown",
    }


def _ram() -> str:
    values: dict[str, int] = {}
    for line in _read("/proc/meminfo").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].rstrip(":") in (
                "MemTotal", "MemFree", "MemAvailable"):
            try:
                values[parts[0].rstrip(":")] = int(parts[1])
            except ValueError:
                pass
    total = values.get("MemTotal", 0)
    if not total:
        return "(empty)"
    free = values.get("MemFree", 0)
    available = values.get("MemAvailable", free)
    used = total - available

    def gib(kib: int) -> str:
        return f"{kib / 1048576:.1f}Gi"

    return f"{gib(used)}/{gib(total)} ({gib(free)} free)"


def _ram_pressure() -> bool:
    """True when MemAvailable is under 5% of MemTotal."""
    values: dict[str, int] = {}
    for line in _read("/proc/meminfo").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].rstrip(":") in (
                "MemTotal", "MemAvailable"):
            try:
                values[parts[0].rstrip(":")] = int(parts[1])
            except ValueError:
                pass
    total = values.get("MemTotal", 0)
    return bool(total) and values.get("MemAvailable", total) * 20 < total


def sys_diag() -> dict[str, Any]:
    usage = shutil.disk_usage("/")
    load = _read("/proc/loadavg").split()
    processes = sum(1 for entry in Path("/proc").iterdir()
                    if entry.name.isdigit()) if Path("/proc").is_dir() else 0
    sensors = [line for line in run(["sensors"]).splitlines()
               if "Core" in line or "temp" in line]
    return {
        "ram": _ram(),
        "disk": (f"{usage.used / 1073741824:.0f}G/"
                 f"{usage.total / 1073741824:.0f}G "
                 f"({usage.used * 100 // usage.total}% used)"),
        "cpu": " ".join(load[:3]) if load else "(empty)",
        "processes": str(processes),
        "uptime": run(["uptime", "-p"]),
        "temperature": "\n".join(sensors[:3]) if sensors else "N/A",
    }


def service_diag() -> dict[str, Any]:
    return {
        "openfang": run(
            ["systemctl", "--user", "is-active", "openfang-daemon.service"])
            or "inactive",
        "ssh": run(["systemctl", "is-active", "ssh.service"]) or "inactive",
        "cron": run(["systemctl", "is-active", "cron.service"]) or "inactive",
    }


def config_diag() -> dict[str, Any]:
    catalog = Path.home() / ".deepseek" / "mcp.json"
    try:
        data = json.loads(catalog.read_text(encoding="utf-8"))
        servers = data.get("servers") if isinstance(data, dict) else None
        count = str(len(servers)) if isinstance(servers, dict) else "error"
    except (OSError, json.JSONDecodeError):
        count = "error"
    # Count only: config values are never read into the output.
    config_text = _read(str(Path.home() / ".deepseek" / "config.toml"))
    return {
        "mcp_servers": count,
        "deepseek_config": str(config_text.count("api_key")),
    }


def diagnose() -> dict[str, Any]:
    diag: dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "network": net_diag(),
        "system": sys_diag(),
        "services": service_diag(),
        "config": config_diag(),
    }
    suggestions: list[str] = []
    if diag["network"]["connectivity"] == "OFFLINE":
        suggestions.append("Rete OFFLINE — verifica WiFi/Ethernet fisico")
        suggestions.append(
            "NetworkManager: " + str(diag["network"]["networkmanager"]))
        suggestions.append(
            "Riavvio NetworkManager: solo con gate operatore esplicito")
        suggestions.append(
            "Verifica reti visibili da impostazioni di sistema / nmcli")
    if _ram_pressure():
        suggestions.append("RAM quasi esaurita — chiudi processi pesanti")
    if "inactive" in str(diag["services"].get("openfang", "")):
        suggestions.append(
            "OpenFang fermo — systemctl --user restart openfang-daemon")
    diag["suggestions"] = suggestions
    return diag


def handle(req: dict[str, Any]) -> dict[str, Any]:
    method = req.get("method", "")
    rid = req.get("id", 0)
    if method == "tools/list":
        tools = [
            {"name": "fangbridge_diag",
             "description": "Diagnostica completa offline "
                            "(rete, sistema, servizi, config)",
             "inputSchema": {"type": "object"}},
            {"name": "fangbridge_diag_network",
             "description": "Solo diagnostica di rete",
             "inputSchema": {"type": "object"}},
        ]
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": tools}}
    if method == "tools/call":
        params = req.get("params", {})
        tool = params.get("name", "") if isinstance(params, dict) else ""
        if tool == "fangbridge_diag":
            result: Any = diagnose()
        elif tool == "fangbridge_diag_network":
            result = net_diag()
        else:
            result = {"error": "unknown tool"}
        return {"jsonrpc": "2.0", "id": rid,
                "result": {"content": [
                    {"type": "text",
                     "text": json.dumps(result, indent=2)}]}}
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": "not found"}}


def main() -> None:
    if len(sys.argv) > 1:
        print(json.dumps(diagnose(), indent=2))
        return
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)  # type: ignore[no-untyped-call]


if __name__ == "__main__":
    main()
