# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Diagnostic Agent
Non serve un LLM locale — diagnosi istantanea, 0 RAM, risultati precisi.
Quando la rete è offline, esegue check locali e suggerisce fix.
"""

import json
import subprocess
import sys
import time


def run(cmd):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5)
        return r.stdout.strip() or r.stderr.strip() or "(empty)"
    except subprocess.TimeoutExpired:
        return "(timeout)"
    except Exception as e:
        return f"(error: {e})"


def net_diag():
    """Network diagnostic — works offline."""
    return {
        "hostname": run("hostname"),
        "interfaces": run(
            "ip -br addr 2>/dev/null || ifconfig 2>/dev/null | grep -E '^[a-z]|inet '"
        ),
        "dns": run("cat /etc/resolv.conf 2>/dev/null | grep nameserver"),
        "gateway": run("ip route | grep default | head -1"),
        "ping_self": run(
            "ping -c1 -W2 127.0.0.1 2>&1 | grep -E '1 received|0 received'"
        ),
        "ping_1_1_1_1": run(
            "ping -c1 -W2 1.1.1.1 2>&1 | grep -E '1 received|0 received'"
        ),
        "connectivity": "OFFLINE"
        if "0 received" in run("ping -c1 -W2 1.1.1.1 2>&1")
        else "ONLINE",
        "networkmanager": run(
            "systemctl is-active NetworkManager 2>/dev/null || echo unknown"
        ),
    }


def sys_diag():
    return {
        "ram": run('free -h | grep Mem | awk \'{print $3 "/" $2 " (" $4 " free)"}\''),
        "disk": run('df -h / | tail -1 | awk \'{print $3 "/" $2 " (" $5 " used)"}\''),
        "cpu": run("cat /proc/loadavg | awk '{print $1, $2, $3}'"),
        "processes": run("ps aux | wc -l"),
        "uptime": run("uptime -p"),
        "temperature": run(
            "sensors 2>/dev/null | grep -E 'Core|temp' | head -3 || echo N/A"
        ),
    }


def service_diag():
    return {
        "openfang": run(
            "systemctl --user is-active openfang-daemon 2>/dev/null || echo inactive"
        ),
        "ssh": run("systemctl is-active ssh 2>/dev/null || echo inactive"),
        "cron": run("systemctl is-active cron 2>/dev/null || echo inactive"),
    }


def config_diag():
    return {
        "mcp_servers": run(
            'python3 -c \'import json; c=json.load(open("$HOME/.deepseek/mcp.json")); print(len(c["servers"]))\' 2>/dev/null || echo error'
        ),
        "deepseek_config": run(
            "grep -c 'api_key' ~/.deepseek/config.toml 2>/dev/null || echo 0"
        ),
    }


def diagnose():
    d = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "network": net_diag(),
        "system": sys_diag(),
        "services": service_diag(),
        "config": config_diag(),
    }

    # Suggestions based on findings
    suggestions = []
    if d["network"]["connectivity"] == "OFFLINE":
        suggestions.append("Rete OFFLINE — verifica WiFi/Ethernet fisico")
        if "NetworkManager" in d["network"].get("networkmanager", ""):
            suggestions.append("NetworkManager: " + d["network"]["networkmanager"])
        suggestions.append("Prova: sudo systemctl restart NetworkManager")
        suggestions.append(
            "Prova: nmcli device wifi list && nmcli device wifi connect <SSID>"
        )

    if "0.00" in d["system"]["ram"]:
        suggestions.append("RAM quasi esaurita — chiudi processi pesanti")

    if "inactive" in d["services"].get("openfang", ""):
        suggestions.append("OpenFang fermo — systemctl --user restart openfang-daemon")

    d["suggestions"] = suggestions
    return d


def handle(req):
    method = req.get("method", "")
    rid = req.get("id", 0)
    if method == "tools/list":
        tools = [
            {
                "name": "fangbridge_diag",
                "description": "Diagnostica completa offline (rete, sistema, servizi, config)",
                "inputSchema": {"type": "object"},
            },
            {
                "name": "fangbridge_diag_network",
                "description": "Solo diagnostica di rete",
                "inputSchema": {"type": "object"},
            },
        ]
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": tools}}
    if method == "tools/call":
        params = req.get("params", {})
        tool = params.get("name", "")
        if tool == "fangbridge_diag":
            result = diagnose()
        elif tool == "fangbridge_diag_network":
            result = net_diag()
        else:
            result = {"error": "unknown tool"}
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "content": [{"type": "text", "text": json.dumps(result, indent=2)}]
            },
        }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "not found"},
    }


def main() -> None:
    if len(sys.argv) > 1:
        # CLI mode: diagnostica diretta
        print(json.dumps(diagnose(), indent=2))
        return
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)


if __name__ == "__main__":
    main()
