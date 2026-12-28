#!/usr/bin/env python3
"""FangBridge APT MCP — Package management via sudo vault. 0€, ~5 MB RAM.

Fase240 hardening: argv-only subprocess (mai shell), password sudo solo
via stdin (mai in argv/shell), allowlist comandi apt/snap, nomi pacchetto
validati con regex Debian, sudo_unlock verifica prima di salvare (600
atomico). Modulo system: gate operator esplicito, mai live/default.
"""

import json
import os
import re
import subprocess
from typing import Any

try:
    import fangbridge_secrets  # noqa: F401 — carica secrets.env se presente
except ImportError:
    pass
PASS_FILE = os.path.expanduser("~/.deepseek/data/sudo_pass")

# Debian package name: lowercase, starts alnum, then alnum/+/-/. ;
# optional :arch suffix. Rejects shell metachars, leading '-', options.
_PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]{1,}(?::[a-z0-9][a-z0-9-]*)?$")
_QUERY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+._ -]{0,99}$")
_FILTER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+.:*?_-]{0,99}$")
_MAX_PACKAGES = 50
# Exact argv prefixes this module may ever run under sudo.
_ALLOWED_PREFIXES = (
    ("apt-get", "install", "-y"),
    ("apt-get", "update", "-qq"),
    ("apt-get", "remove", "-y"),
    ("apt-get", "upgrade", "-s", "-y"),
    ("snap", "refresh"),
)


def _load_pass() -> str:
    p = os.environ.get("FANGBRIDGE_SUDO_PASS", "")
    if p:
        return p
    try:
        if os.path.exists(PASS_FILE):
            with open(PASS_FILE) as f:
                p = f.read().strip()
            if p:
                return p
    except OSError:
        pass
    return ""


PASS = _load_pass()


def validate_packages(packages: Any) -> list[str]:
    """Return validated package list or raise ValueError (injection-safe)."""
    if isinstance(packages, str):
        items = packages.split()
    elif isinstance(packages, (list, tuple)):
        items = [str(x) for x in packages]
    else:
        raise ValueError("packages deve essere stringa o lista")
    if not items or len(items) > _MAX_PACKAGES:
        raise ValueError("numero pacchetti non valido")
    for name in items:
        if not _PACKAGE_RE.match(name):
            raise ValueError(f"nome pacchetto non valido: {name!r}")
    return items


def _validate_argv(argv: Any) -> list[str]:
    argv = [str(x) for x in argv]
    for prefix in _ALLOWED_PREFIXES:
        if tuple(argv[: len(prefix)]) == prefix:
            rest = argv[len(prefix):]
            if prefix[:2] in (("apt-get", "install"), ("apt-get", "remove")):
                validate_packages(rest)
            elif rest:
                raise ValueError(f"argomenti non ammessi per {prefix}")
            return argv
    raise ValueError(f"comando non in allowlist: {argv[:3]!r}")


def _sudo_cached() -> bool:
    """True se sudo ha credenziali in cache (dopo sudo_unlock o sudo manuale)."""
    try:
        r = subprocess.run(
            ["sudo", "-n", "true"], capture_output=True, timeout=5)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _run(argv: Any, timeout: int = 60) -> dict[str, Any]:
    """Run an allowlisted argv under sudo; password only via stdin."""
    try:
        argv = _validate_argv(argv)
    except ValueError as e:
        return {"error": str(e)}
    timeout = max(1, min(int(timeout), 600))
    # 1. Credenziali in cache (nessuna password necessaria)
    if _sudo_cached():
        try:
            r = subprocess.run(
                ["sudo", "-n", *argv],
                capture_output=True, text=True, timeout=timeout)
            return {"ok": r.returncode == 0, "stdout": r.stdout[-500:],
                    "stderr": r.stderr[-200:], "mode": "cached"}
        except subprocess.TimeoutExpired:
            return {"error": f"timeout {timeout}s"}
        except OSError as e:
            return {"error": str(e)[:200]}
    # 2. Password salvata: solo stdin di `sudo -S`, mai argv/shell.
    if PASS:
        try:
            r = subprocess.run(
                ["sudo", "-S", "-p", "", *argv],
                input=PASS + "\n",
                capture_output=True, text=True, timeout=timeout)
            return {"ok": r.returncode == 0, "stdout": r.stdout[-500:],
                    "stderr": r.stderr[-200:], "mode": "password"}
        except subprocess.TimeoutExpired:
            return {"error": f"timeout {timeout}s"}
        except OSError as e:
            return {"error": str(e)[:200]}
    # 3. Nessuna credenziale
    return {"error": "sudo richiesto: usa il tool sudo_unlock una volta "
            "per sbloccare (la sessione sudo resta valida ~15 min)"}


def sudo_unlock(password: str) -> dict[str, Any]:
    """Verifica la password via stdin, poi la salva atomica 600 e riscalda
    la cache sudo. Una password errata non viene mai persistita."""
    global PASS
    if not password or len(password) < 3:
        return {"unlocked": False, "error": "password mancante"}
    try:
        r = subprocess.run(
            ["sudo", "-S", "-p", "", "-v"],
            input=password + "\n",
            capture_output=True, text=True, timeout=10)
        if r.returncode != 0:
            return {"unlocked": False,
                    "error": "password errata: " + r.stderr.strip()[:120]}
        os.makedirs(os.path.dirname(PASS_FILE), exist_ok=True)
        tmp = PASS_FILE + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, password.encode())
        finally:
            os.close(fd)
        os.replace(tmp, PASS_FILE)
        os.chmod(PASS_FILE, 0o600)
        PASS = password
        return {"unlocked": True, "mode": "cached",
                "note": "sessione sudo valida ~15 min"}
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"unlocked": False, "error": str(e)[:200]}


def sudo_status() -> dict[str, Any]:
    """Stato credenziali sudo: cache attiva? password salvata?"""
    return {"cache_active": _sudo_cached(), "password_stored": bool(PASS)}


def _apt_search(query: Any) -> dict[str, Any]:
    if not isinstance(query, str) or not _QUERY_RE.match(query.strip()):
        return {"error": "query non valida"}
    try:
        r = subprocess.run(
            ["apt-cache", "search", query.strip()],
            capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)[:200]}
    return {"query": query,
            "results": r.stdout.strip().split("\n")[:10] if r.stdout.strip() else []}


def _apt_list(filter_pattern: Any) -> dict[str, Any]:
    argv = ["dpkg", "-l"]
    if filter_pattern:
        if not isinstance(filter_pattern, str) or not _FILTER_RE.match(filter_pattern):
            return {"error": "filter non valido"}
        argv += ["--", filter_pattern]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)[:200]}
    packages = []
    for line in r.stdout.splitlines():
        if line.startswith("ii"):
            fields = line.split()
            if len(fields) >= 3:
                packages.append(f"{fields[1]} {fields[2]}")
    return {"packages": packages[:20]}


def _snap_list() -> dict[str, Any]:
    try:
        r = subprocess.run(
            ["snap", "list"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)[:200]}
    return {"snaps": r.stdout.strip().split("\n")[:20] if r.stdout.strip() else []}


def _packages_argv(action: str, packages: Any) -> dict[str, Any]:
    try:
        names = validate_packages(packages)
    except ValueError as e:
        return {"error": str(e)}
    return _run(["apt-get", action, "-y", *names],
                120 if action == "install" else 60)


_TOOLS = [
    ("apt_install", "Install packages via apt (autonomous, sudo from vault).",
     {"packages": {"type": "string"}}, ["packages"]),
    ("apt_update", "Run apt-get update.", {}, []),
    ("apt_search", "Search packages in apt.",
     {"query": {"type": "string"}}, ["query"]),
    ("apt_list", "List installed packages.",
     {"filter": {"type": "string"}}, []),
    ("apt_remove", "Remove packages via apt.",
     {"packages": {"type": "string"}}, ["packages"]),
    ("apt_upgrade_dry_run",
     "Simula l'aggiornamento (apt-get upgrade -s). Mostra cosa verrebbe "
     "aggiornato senza toccare nulla.", {}, []),
    ("snap_list", "Lista pacchetti snap installati.", {}, []),
    ("snap_refresh", "Aggiorna i pacchetti snap.", {}, []),
    ("sudo_unlock",
     "Sblocca sudo una volta: salva la password e riscalda la cache. "
     "Dopo di che i tool sudo funzionano senza richiederla (~15 min).",
     {"password": {"type": "string"}}, ["password"]),
    ("sudo_status", "Stato credenziali sudo: cache attiva? password salvata?",
     {}, []),
]


def handle(req: dict[str, Any]) -> dict[str, Any]:
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": name, "description": desc,
             "inputSchema": {"type": "object", "properties": props,
                             **({"required": reqd} if reqd else {})}}
            for name, desc, props, reqd in _TOOLS]}}
    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {}) or {}
        if t == "apt_install":
            r = _packages_argv("install", a.get("packages", ""))
        elif t == "apt_update":
            r = _run(["apt-get", "update", "-qq"], 60)
        elif t == "apt_search":
            r = _apt_search(a.get("query", ""))
        elif t == "apt_list":
            r = _apt_list(a.get("filter", ""))
        elif t == "apt_remove":
            r = _packages_argv("remove", a.get("packages", ""))
        elif t == "apt_upgrade_dry_run":
            r = _run(["apt-get", "upgrade", "-s", "-y"], 120)
        elif t == "snap_list":
            r = _snap_list()
        elif t == "snap_refresh":
            r = _run(["snap", "refresh"], 300)
        elif t == "sudo_unlock":
            r = sudo_unlock(a.get("password", ""))
        elif t == "sudo_status":
            r = sudo_status()
        else:
            r = None
        if r is not None:
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [
                {"type": "text", "text": json.dumps(r, indent=2)}]}}
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": "Unknown"}}


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
