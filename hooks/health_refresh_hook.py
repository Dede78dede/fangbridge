#!/usr/bin/env python3
"""turn_end hook — health reale dei core MCP (F3-06/07/08).

- Probe JSON-RPC strutturato (initialize + tools/list), NON substring match.
- config_is_enabled canonica: disabled=True vince, enabled assente -> True.
- Concorrenza bassa (2 worker), deadline globale, kill del process group.
- Errori classificati: timeout / spawn_error / protocol_error.
"""
import json, os, sys, time, subprocess, threading

MCP = os.path.expanduser("~/.deepseek/mcp.json")
MCP_DIR = os.path.expanduser("~/.deepseek/mcp-servers")
INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                   "clientInfo": {"name": "health-hook", "version": "1"}}}
TOOLS = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
MAX_WORKERS = 2
GLOBAL_DEADLINE = 8.0
CORE_CAP = 9


def config_is_enabled(v):
    """F3-07: disabled=True vince; enabled assente -> True (default)."""
    if not isinstance(v, dict):
        return False
    if v.get("disabled") is True:
        return False
    return bool(v.get("enabled", True))


def _kill_group(p):
    try:
        import signal
        os.killpg(os.getpgid(p.pid), signal.SIGKILL)
    except Exception:
        pass


def probe(cmd, args, timeout=4.0):
    """F3-06: parse JSON-RPC line-delimited; verifica initialize + tools/list."""
    t0 = time.time()
    try:
        p = subprocess.Popen([cmd] + args, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             cwd=MCP_DIR, start_new_session=True)
    except Exception as e:
        return False, 0.0, "spawn_error:" + str(e)[:60]
    payload = (json.dumps(INIT) + "\n" + json.dumps(TOOLS) + "\n").encode()
    try:
        out, _ = p.communicate(payload, timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_group(p)
        return False, (time.time() - t0) * 1000, "timeout"
    init_ok = tools_ok = False
    for line in (out or b"").decode(errors="replace").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if obj.get("id") == 1 and isinstance(obj.get("result"), dict):
            r = obj["result"]
            init_ok = "serverInfo" in r and "protocolVersion" in r
        elif obj.get("id") == 2 and isinstance(obj.get("result"), dict):
            tools_ok = isinstance(obj["result"].get("tools"), list)
    ok = p.returncode in (0, None) and init_ok and tools_ok
    return ok, (time.time() - t0) * 1000, "ok" if ok else "protocol_error"


def main():
    try:
        with open(MCP) as f:
            cfg = json.load(f)
        sys.path.insert(0, MCP_DIR)
        from fangbridge_health import record_success, record_failure
    except Exception:
        sys.exit(0)

    servers = [(k, v) for k, v in cfg.get("servers", {}).items() if config_is_enabled(v)]
    deadline = time.time() + GLOBAL_DEADLINE

    def worker(k, v):
        if time.time() > deadline:
            return
        cmd = v.get("command")
        args = v.get("args") or []
        remaining = max(0.5, deadline - time.time())
        ok, lat, cls = probe(cmd, args, timeout=min(4.0, remaining))
        if ok:
            record_success(k, lat)
        else:
            record_failure(k, cls)

    threads = []
    for k, v in servers[:CORE_CAP]:
        if time.time() > deadline:
            break
        while sum(1 for t in threads if t.is_alive()) >= MAX_WORKERS:
            time.sleep(0.05)
        t = threading.Thread(target=worker, args=(k, v), daemon=True)
        t.start()
        threads.append(t)
    for t in threads:
        t.join(timeout=max(0.1, deadline - time.time()))
    sys.exit(0)


if __name__ == "__main__":
    main()
