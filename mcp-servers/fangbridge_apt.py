#!/usr/bin/env python3
"""FangBridge APT MCP — Package management via sudo vault. 0€, ~5 MB RAM."""

import json
import os
import subprocess

try:
    import fangbridge_secrets  # noqa: F401 — carica secrets.env se presente
except ImportError:
    pass
PASS_FILE = os.path.expanduser("~/.deepseek/data/sudo_pass")


def _load_pass():
    p = os.environ.get("FANGBRIDGE_SUDO_PASS", "")
    if p:
        return p
    try:
        if os.path.exists(PASS_FILE):
            p = open(PASS_FILE).read().strip()
            if p:
                return p
    except Exception:
        pass
    return ""


PASS = _load_pass()


def _sudo_cached():
    """True se sudo ha credenziali in cache (dopo sudo_unlock o sudo manuale)."""
    try:
        r = subprocess.run("sudo -n true", shell=True, capture_output=True, timeout=5)
        return r.returncode == 0
    except Exception:
        return False


def _run(cmd, timeout=60):
    # 1. Credenziali in cache (nessuna password necessaria)
    if _sudo_cached():
        try:
            r = subprocess.run(
                f"sudo -n {cmd}",
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return {
                "ok": r.returncode == 0,
                "stdout": r.stdout[-500:],
                "stderr": r.stderr[-200:],
                "mode": "cached",
            }
        except subprocess.TimeoutExpired:
            return {"error": f"timeout {timeout}s"}
    # 2. Password salvata (da sudo_unlock o env)
    if PASS:
        try:
            r = subprocess.run(
                f"echo '{PASS}' | sudo -S {cmd}",
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return {
                "ok": r.returncode == 0,
                "stdout": r.stdout[-500:],
                "stderr": r.stderr[-200:],
                "mode": "password",
            }
        except subprocess.TimeoutExpired:
            return {"error": f"timeout {timeout}s"}
        except Exception as e:
            return {"error": str(e)[:200]}
    # 3. Nessuna credenziale
    return {
        "error": "sudo richiesto: usa il tool sudo_unlock una volta per sbloccare "
        "(la sessione sudo resta valida ~15 min)"
    }


def sudo_unlock(password: str) -> dict:
    """Salva la password (file chmod 600) e riscalda la cache sudo.
    Dopo lo sblocco i tool sudo funzionano in modalità cached senza richiederla."""
    global PASS
    if not password or len(password) < 3:
        return {"unlocked": False, "error": "password mancante"}
    try:
        os.makedirs(os.path.dirname(PASS_FILE), exist_ok=True)
        with open(PASS_FILE, "w") as f:
            f.write(password)
        os.chmod(PASS_FILE, 0o600)
        r = subprocess.run(
            f"echo '{password}' | sudo -S -v",
            shell=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if r.returncode == 0:
            PASS = password
            return {
                "unlocked": True,
                "mode": "cached",
                "note": "sessione sudo valida ~15 min",
            }
        return {
            "unlocked": False,
            "error": "password errata: " + r.stderr.strip()[:120],
        }
    except Exception as e:
        return {"unlocked": False, "error": str(e)[:200]}


def sudo_status() -> dict:
    """Stato credenziali sudo: cache attiva? password salvata?"""
    return {"cache_active": _sudo_cached(), "password_stored": bool(PASS)}


def handle(req):
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "apt_install",
                        "description": "Install packages via apt (autonomous, sudo from vault).",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"packages": {"type": "string"}},
                            "required": ["packages"],
                        },
                    },
                    {
                        "name": "apt_update",
                        "description": "Run apt-get update.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "apt_search",
                        "description": "Search packages in apt.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"query": {"type": "string"}},
                            "required": ["query"],
                        },
                    },
                    {
                        "name": "apt_list",
                        "description": "List installed packages.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"filter": {"type": "string"}},
                        },
                    },
                    {
                        "name": "apt_remove",
                        "description": "Remove packages via apt.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"packages": {"type": "string"}},
                            "required": ["packages"],
                        },
                    },
                    {
                        "name": "apt_upgrade_dry_run",
                        "description": "Simula l'aggiornamento (apt-get upgrade -s). Mostra cosa verrebbe aggiornato senza toccare nulla.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "snap_list",
                        "description": "Lista pacchetti snap installati.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "snap_refresh",
                        "description": "Aggiorna i pacchetti snap.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "sudo_unlock",
                        "description": "Sblocca sudo una volta: salva la password e riscalda la cache. Dopo di che i tool sudo funzionano senza richiederla (~15 min).",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"password": {"type": "string"}},
                            "required": ["password"],
                        },
                    },
                    {
                        "name": "sudo_status",
                        "description": "Stato credenziali sudo: cache attiva? password salvata?",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }
    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})
        r = (
            _run(f"apt-get install -y {a.get('packages', '')}", 120)
            if t == "apt_install"
            else _run("apt-get update -qq", 60)
            if t == "apt_update"
            else {
                "query": a.get("query", ""),
                "results": subprocess.run(
                    ["apt-cache", "search", a.get("query", "")],
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                .stdout.strip()
                .split("\n")[:10],
            }
            if t == "apt_search"
            else {
                "packages": subprocess.run(
                    f"dpkg -l {a.get('filter', '')} 2>/dev/null|grep '^ii'|awk '{{print $2,$3}}'",
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                .stdout.strip()
                .split("\n")[:20]
            }
            if t == "apt_list"
            else _run(f"apt-get remove -y {a.get('packages', '')}", 60)
            if t == "apt_remove"
            else _run("apt-get upgrade -s -y", 120)
            if t == "apt_upgrade_dry_run"
            else {
                "snaps": subprocess.run(
                    ["snap", "list"], capture_output=True, text=True, timeout=10
                )
                .stdout.strip()
                .split("\n")[:20]
            }
            if t == "snap_list"
            else _run("snap refresh", 300)
            if t == "snap_refresh"
            else sudo_unlock(a.get("password", ""))
            if t == "sudo_unlock"
            else sudo_status()
            if t == "sudo_status"
            else None
        )
        if r:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(r, indent=2)}]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
