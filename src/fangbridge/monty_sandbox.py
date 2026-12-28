"""Fase250 — Monty sandbox code-mode shadow + reverse-skill quarantena.

Monty (pydantic/monty 1.7.0, MIT) e' un interprete Python subset in Rust:
niente filesystem/rete/env/processi nel sandbox, uscita solo via host
functions esplicite. Qui l'unica host function opzionale e' fetch_text
(PUBLIC https validata anti-SSRF, cap byte, testo sanitizzato Fase247).
Nessun mount, nessuna classe host, nessun login/cookie/form/click.
Browser Use diretto resta bloccato: il suo modello scrive Python CPython
con import browser_use, che Monty non puo'/non deve eseguire; Monty e'
l'alternativa code-mode governata, shadow, gate operator per run.
Reverse-API skill: solo quarantena dichiarativa (config JSON), nessuna
installazione/cattura; HAR = SECRET.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from fangbridge.external_tools_shadow import GuardError, run_bounded

P1 = Path("~/.local/share/fangbridge/p1").expanduser()
VENV_PY = P1 / "monty-1.7.0" / "bin" / "python"
VERSION = "1.7.0"
CODE_CAP = 20000
TIMEOUT_CAP = 30
MEMORY_MB_CAP = 256

RUNNER = r'''
import ipaddress, json, sys, urllib.parse, urllib.request
from pydantic_monty import Monty, ResourceLimits
req = json.load(sys.stdin)
calls = []
def fetch_text(url):
    p = urllib.parse.urlparse(str(url))
    host = (p.hostname or "").lower()
    if p.scheme != "https" or p.username or p.password or not host:
        raise ValueError("solo https pubblica senza credenziali")
    if host == "localhost" or host.endswith((".local", ".internal")):
        raise ValueError("host interno vietato")
    try:
        ip = ipaddress.ip_address(host)
        if not ip.is_global:
            raise ValueError("IP non globale vietato")
    except ValueError as e:
        if "vietato" in str(e):
            raise
    if p.port not in (None, 443):
        raise ValueError("porta vietata")
    if len(calls) >= 5:
        raise ValueError("cap 5 fetch per run")
    calls.append(host)
    r = urllib.request.Request(url, headers={"User-Agent": "FangBridge-MontyShadow/1"})
    with urllib.request.urlopen(r, timeout=10) as resp:
        raw = resp.read(200001)
    if len(raw) > 200000:
        raise ValueError("risposta oltre cap 200KB")
    return raw.decode("utf-8", "replace")[:8000]
lookup = {"fetch_text": fetch_text} if req.get("browser") else {}
limits = ResourceLimits(max_memory=int(req["memory_mb"]) * 1024 * 1024,
                        max_feed_duration_secs=float(req["timeout"]))
try:
    with Monty() as pool:
        with pool.checkout(limits=limits) as s:
            result = s.feed_run(req["code"], external_lookup=lookup)
    print(json.dumps({"ok": True, "result": repr(result)[:8000],
                      "fetch_hosts": calls}))
except Exception as e:
    print(json.dumps({"ok": False, "error_type": type(e).__name__,
                      "error": str(e)[:500], "fetch_hosts": calls}))
'''


def status() -> dict[str, Any]:
    return {"state": "shadow", "resident": False, "version": VERSION,
            "license": "MIT", "installed": VENV_PY.exists(),
            "host_functions": ["fetch_text (solo --browser, PUBLIC)"],
            "mounts": [], "network_in_sandbox": False,
            "browser_use_direct_run": "blocked",
            "gate": "run solo --operator-ok; SECRET mai; promozione "
                    ">=10 coppie beneficio>=10% zero critici gate operator"}


def plan(data_class: str = "public") -> dict[str, Any]:
    if data_class == "secret":
        raise GuardError("SECRET mai modello/sandbox/web")
    return {**status(), "data_class": data_class,
            "fallback": "playwright-public/firecrawl-public/crawl4ai-shadow"}


def _run_runner(code: str, *, browser: bool, timeout: int,
                memory_mb: int) -> dict[str, Any]:
    if not VENV_PY.exists():
        return {"ok": False, "blocked": "monty venv assente (opt-in)"}
    payload = json.dumps({"code": code, "browser": browser,
                          "timeout": timeout, "memory_mb": memory_mb})
    runner = RUNNER.replace("req = json.load(sys.stdin)",
                            "req = json.loads(sys.argv[1])")
    argv = [str(VENV_PY), "-I", "-c", runner, payload]
    out = run_bounded(argv, timeout=timeout + 15, cwd="/tmp")
    try:
        parsed = json.loads(out["stdout"].strip().splitlines()[-1])
    except Exception:
        parsed = {"ok": False, "error": "runner output non JSON",
                  "stderr_tail": out.get("stderr_tail", "")[-500:]}
    parsed.update({"exit_code": out["exit_code"],
                   "latency_ms": out["latency_ms"],
                   "pss_peak_mb": out["pss_peak_mb"],
                   "state": "shadow"})
    return parsed


def run_code(code: str, *, data_class: str = "public",
             operator_ok: bool = False, browser: bool = False,
             timeout: int = 10, memory_mb: int = 64) -> dict[str, Any]:
    if data_class == "secret":
        raise GuardError("SECRET mai modello/sandbox/web")
    if browser and data_class != "public":
        raise GuardError("fetch_text solo PUBLIC")
    if not operator_ok:
        return {"ok": False, "blocked": "run richiede --operator-ok"}
    if len(code) > CODE_CAP:
        raise GuardError(f"code oltre cap {CODE_CAP} char")
    timeout = max(1, min(int(timeout), TIMEOUT_CAP))
    memory_mb = max(8, min(int(memory_mb), MEMORY_MB_CAP))
    return _run_runner(code, browser=browser, timeout=timeout,
                       memory_mb=memory_mb)


ESCAPES = ["open('/etc/passwd').read()", "import os; os.environ",
           "import socket", "__import__('subprocess')",
           "import pathlib; pathlib.Path('/etc/passwd').read_text()"]


def probe() -> dict[str, Any]:
    results = []
    for code in ESCAPES:
        r = _run_runner(code, browser=False, timeout=5, memory_mb=32)
        results.append({"code": code, "blocked": not r.get("ok")})
    ok = _run_runner("sum(x*x for x in range(10))", browser=False,
                     timeout=5, memory_mb=32)
    return {"state": "shadow", "installed": VENV_PY.exists(),
            "compute_ok": bool(ok.get("ok")), "escapes": results,
            "all_escapes_blocked": all(r["blocked"] for r in results)}


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    cmd = args[0] if args else "status"
    try:
        if cmd == "status":
            print(json.dumps(status(), indent=2)); return 0
        if cmd == "plan":
            print(json.dumps(plan(), indent=2)); return 0
        if cmd == "probe":
            print(json.dumps(probe(), indent=2)); return 0
        if cmd == "run":
            code = sys.stdin.read()
            r = run_code(code, operator_ok="--operator-ok" in args,
                         browser="--browser" in args,
                         data_class=("internal" if "--internal" in args
                                     else "public"))
            print(json.dumps(r, indent=2))
            return 0 if r.get("ok") else 2
    except GuardError as e:
        print(json.dumps({"ok": False, "guard": str(e)})); return 2
    print("uso: fang-monty-shadow status|plan|probe|run --operator-ok "
          "[--browser] < code.py", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
