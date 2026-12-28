#!/usr/bin/env python3
"""turn_end hook — health reale dei core MCP (F3-06/07/08).

- Probe JSON-RPC strutturato (initialize + tools/list), NON substring match.
- config_is_enabled canonica: disabled=True vince, enabled assente -> True.
- Concorrenza bassa (2 worker), deadline globale, kill del process group.
- Errori classificati: timeout / spawn_error / protocol_error.
"""
import json
import os
import subprocess
import sys
import threading
import time
from typing import Any

def _resolve_root() -> str:
    """FANGBRIDGE_ROOT > checkout che contiene hooks/ > ~/.deepseek.

    Deployment personale invariato: hook in ~/.deepseek/hooks risolve
    ~/.deepseek. Checkout CI/team risolve la root del checkout, senza
    dipendere da HOME o da una directory personale inesistente.
    """
    explicit = os.environ.get("FANGBRIDGE_ROOT", "").strip()
    if explicit:
        return os.path.expanduser(explicit)
    checkout = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(checkout, "mcp-servers")):
        return checkout
    return os.path.expanduser("~/.deepseek")


ROOT = _resolve_root()
MCP = os.path.join(ROOT, "mcp.json")
MCP_DIR = os.path.join(ROOT, "mcp-servers")
INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                   "clientInfo": {"name": "health-hook", "version": "1"}}}
INITIALIZED = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
TOOLS = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
MAX_WORKERS = 2
GLOBAL_DEADLINE = 8.0
CORE_SERVERS = ("codebase-memory", "Engram", "fangbridge-contract")


def config_is_enabled(v: object) -> bool:
    """F3-07: disabled=True vince; enabled assente -> True (default)."""
    if not isinstance(v, dict):
        return False
    if v.get("disabled") is True:
        return False
    return bool(v.get("enabled", True))


def probe(cmd: str, args: list[str], timeout: float = 4.0,
          env: dict[str, str] | None = None) -> tuple[bool, float, str]:
    """Strict MCP lifecycle via bounded runner; reap in every branch."""
    t0 = time.monotonic()
    payload = "\n".join(json.dumps(x) for x in (INIT, INITIALIZED, TOOLS)) + "\n"
    try:
        sys.path.insert(0, MCP_DIR)
        from fangbridge_proc import run_bounded
        # Least-privilege env: hooks must not leak every secret in the
        # process env to probed servers; config env is explicit.
        merged = {k: os.environ[k] for k in
                  ("PATH", "HOME", "LANG", "LC_ALL", "USER", "TMPDIR")
                  if k in os.environ}
        merged.update(env or {})
        r = run_bounded([cmd] + list(args), timeout=timeout, cwd=MCP_DIR,
                        input_text=payload, env=merged, output_cap=262_144)
    except Exception as e:
        return False, 0.0, "spawn_error:" + str(e)[:60]
    if r["timed_out"]:
        return False, (time.monotonic()-t0)*1000, "timeout"
    if r["returncode"] == -1 and not r["stdout"]:
        return False, (time.monotonic()-t0)*1000, "spawn_error:" + r["stderr"][:60]
    init_ok = tools_ok = False
    for line in r["stdout"].splitlines():
        try: obj = json.loads(line)
        except Exception: continue
        if obj.get("id") == 1 and isinstance(obj.get("result"), dict):
            init_ok = "serverInfo" in obj["result"] and "protocolVersion" in obj["result"]
        elif obj.get("id") == 2 and isinstance(obj.get("result"), dict):
            tools_ok = isinstance(obj["result"].get("tools"), list)
    ok = r["returncode"] in (0, None) and init_ok and tools_ok
    return ok, (time.monotonic()-t0)*1000, "ok" if ok else "protocol_error"

def main() -> None:
    try:
        with open(MCP) as f:
            cfg = json.load(f)
        sys.path.insert(0, MCP_DIR)
        from fangbridge_health import record_failure, record_success
    except Exception:
        sys.exit(0)

    configured = cfg.get("servers", {})
    servers = [(k, configured[k]) for k in CORE_SERVERS if k in configured and config_is_enabled(configured[k])]
    deadline = time.monotonic() + GLOBAL_DEADLINE

    def worker(k: str, v: dict[str, Any]) -> None:
        if time.monotonic() > deadline:
            return
        cmd = str(v.get("command") or "")
        raw_args = v.get("args") or []
        args: list[str] = [str(a) for a in raw_args] \
            if isinstance(raw_args, list) else []
        remaining = max(0.5, deadline - time.monotonic())
        env = v.get("env") if isinstance(v.get("env"), dict) else None
        ok, lat, cls = probe(cmd, args, timeout=min(4.0, remaining), env=env)
        if ok:
            record_success(k, lat)
        else:
            record_failure(k, cls)

    threads: list[threading.Thread] = []
    for k, v in servers:
        if time.monotonic() > deadline:
            break
        while sum(1 for t in threads if t.is_alive()) >= MAX_WORKERS:
            if time.monotonic() > deadline:
                break
            time.sleep(0.05)
        if time.monotonic() > deadline:
            break
        t = threading.Thread(target=worker, args=(k, v), daemon=True)
        t.start()
        threads.append(t)
    for t in threads:
        t.join(timeout=max(0.1, deadline - time.monotonic()))
    sys.exit(0)


if __name__ == "__main__":
    main()
