#!/usr/bin/env python3
"""turn_end hook — rinfresca l'health reale dei server MCP abilitati.

Probe leggero (initialize + tools/list) sui soli server ENABLED in mcp.json,
poi registra esito/latenza tramite fangbridge_health (stessa persistenza e
schema usati dal meta-router). Background, best-effort, mai blocca l'utente.
"""
import json, os, sys, time, subprocess

MCP = os.path.expanduser("~/.deepseek/mcp.json")
MCP_DIR = os.path.expanduser("~/.deepseek/mcp-servers")
INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                   "clientInfo": {"name": "health-hook", "version": "1"}}}
TOOLS = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}


def probe(cmd, args, timeout=4.0):
    t0 = time.time()
    try:
        p = subprocess.Popen([cmd] + args, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             cwd=MCP_DIR)
        payload = (json.dumps(INIT) + "\n" + json.dumps(TOOLS) + "\n").encode()
        out, _ = p.communicate(payload, timeout=timeout)
        ok = p.returncode in (0, None) and b"tools" in out
        return ok, (time.time() - t0) * 1000
    except Exception:
        return False, 0.0


def main():
    try:
        with open(MCP) as f:
            cfg = json.load(f)
        sys.path.insert(0, MCP_DIR)
        from fangbridge_health import record_success, record_failure  # noqa: E402
    except Exception:
        sys.exit(0)  # fail-open

    for name, v in cfg.get("servers", {}).items():
        if not (v.get("enabled") and not v.get("disabled")):
            continue
        cmd = v.get("command")
        args = v.get("args") or []
        if not cmd:
            continue
        ok, lat = probe(cmd, args)
        if ok:
            record_success(name, lat)
        else:
            record_failure(name, "probe failed")
    sys.exit(0)


if __name__ == "__main__":
    main()
