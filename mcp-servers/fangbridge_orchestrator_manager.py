# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Orchestrator Manager — Dynamic MCP server lifecycle."""
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time

from fangbridge_rate_limiter import rate_check

# === AFFINITY MAP ===
AFFINITY_PATH = os.path.expanduser("~/.deepseek/data/SERVER-AFFINITY.json")

def load_affinity():
    """Load server affinity map."""
    try:
        with open(AFFINITY_PATH) as f:
            return json.load(f)
    except:
        return {"servers": {}, "task_to_servers": {}}

def best_servers_for_task(task_type, n=3):
    """Return the best servers for a given task type, sorted by quality."""
    aff = load_affinity()
    candidates = aff.get("task_to_servers", {}).get(task_type, [])
    servers = aff.get("servers", {})
    # Sort by quality score
    ranked = sorted(candidates, key=lambda s: servers.get(s, {}).get("quality_score", 0), reverse=True)
    return ranked[:n]

def warmth_strategy(server_name):
    """Get the warm strategy for a server."""
    aff = load_affinity()
    return aff.get("servers", {}).get(server_name, {}).get("warm_strategy", "on_demand")

def smart_warm_for_task(task_type):
    """Pre-warm the best servers for a specific task."""
    best = best_servers_for_task(task_type, 3)
    warmed = []
    for name in best:
        strategy = warmth_strategy(name)
        if strategy in ("always", "background") or strategy.startswith("on_"):
            ok = warm(name)  # once: the old code warmed on_* servers twice
            warmed.append({"name": name, "ok": ok, "strategy": strategy})
    return warmed

from collections import OrderedDict
from typing import Any

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
DB = os.path.expanduser("~/.deepseek/data/orchestrator.db")
TTL = 300
POOL_MAX = int(os.environ.get("FB_POOL_MAX", 8))
RAM_MIN = 200

os.makedirs(os.path.dirname(DB), exist_ok=True)
conn = sqlite3.connect(DB, check_same_thread=False)
conn.execute('CREATE TABLE IF NOT EXISTS registry(name TEXT PRIMARY KEY, status TEXT DEFAULT "cold", last_used REAL, use_count INTEGER DEFAULT 0, priority INTEGER DEFAULT 5)')
conn.execute('CREATE TABLE IF NOT EXISTS usage_log(ts REAL, server TEXT, tool TEXT, ok INTEGER)')
conn.commit()

_pool: dict[str, Any] = {}
_lock = threading.Lock()
_lru: OrderedDict[str, Any] = OrderedDict()

LOG_FILE = os.path.expanduser("~/.deepseek/logs/orchestrator_manager.log")
def log(msg):
    ts = __import__("time").strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a") as f:
        f.write(f"[{ts}] {msg}\n")

def free_ram():
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except Exception:
        pass
    return 999

def ensure_registry():
    with open(os.path.expanduser("~/.deepseek/mcp.json")) as f:
        data = json.load(f)
    for name in data.get("servers",{}):
        conn.execute('INSERT OR IGNORE INTO registry(name) VALUES(?)',(name,))
    conn.commit()

def warm(name, retries=3, delay=1.0):
    """Warm a server with retry on transient failures."""
    if free_ram() < RAM_MIN: return False

    # Check if already warm
    with _lock:
        if name in _pool:
            p = _pool[name]
            if p.poll() is None:
                log(f"already warm: {name}")
                return True

    for attempt in range(retries):
        try:
            # Evict outside _lock: stop() acquires it (old code deadlocked).
            with _lock:
                old = next(iter(_lru), None) if len(_pool) >= POOL_MAX else None
            if old and old != name:
                stop(old)

            with open(os.path.expanduser("~/.deepseek/mcp.json")) as f:
                cfg = json.load(f).get("servers",{}).get(name,{})
            if not cfg:
                log(f"skip: {name} - not in mcp.json")
                return False
            if cfg.get("disabled"):
                log(f"skip: {name} - disabled")
                return False

            cmd = [cfg["command"]] + cfg.get("args",[])
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
            proc.stdin.write((req+"\n").encode()); proc.stdin.flush()
            time.sleep(0.5)
            import select
            if select.select([proc.stdout], [], [], 3)[0]:
                resp = proc.stdout.readline().decode()
                if "result" in resp:
                    with _lock:
                        _pool[name] = proc
                        _lru[name] = time.time()
                    conn.execute("UPDATE registry SET status=?,last_used=? WHERE name=?",("warm",time.time(),name))
                    conn.commit()
                    log(f"warm: {name} (attempt {attempt+1})")
                    return True
            proc.kill()
            try: proc.wait(timeout=3)  # reap in every branch
            except Exception: pass
        except Exception as e:
            log(f"fail: {name} (attempt {attempt+1}/{retries}) - {e}")

        if attempt < retries - 1:
            time.sleep(delay * (attempt + 1))  # Exponential backoff

    log(f"fail: {name} - exhausted {retries} retries, skipping")
    return False

def stop(name):
    with _lock:
        p = _pool.pop(name, None)
        _lru.pop(name, None)
    if p:
        try: p.kill(); p.wait(timeout=3)
        except: p.terminate()
    conn.execute("UPDATE registry SET status=? WHERE name=?",("cold",name))
    conn.commit()

def touch(name):
    with _lock: _lru[name] = time.time()
    conn.execute("UPDATE registry SET last_used=?,use_count=use_count+1 WHERE name=?",(time.time(),name))
    conn.commit()

def pool_mgr():
    while True:
        now = time.time()
        dead = []
        with _lock:
            for n, p in list(_pool.items()):
                if p.poll() is not None: dead.append(n)
                elif now - _lru.get(n, 0) > TTL: dead.append(n)
        for n in dead: stop(n)
        time.sleep(30)

def get_pool():
    with _lock:
        return {n: {"alive": p.poll() is None, "idle_s": round(time.time()-_lru.get(n,0))} for n,p in _pool.items()}

def handle(req: dict):
    m = req.get("method",""); rid = req.get("id",0)
    if not rate_check(req.get("client_ip","127.0.0.1")):
        return {"jsonrpc":"2.0","id":rid,"error":{"code":429,"message":"Too Many Requests"}}
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"orch_warm","description":"Start server","inputSchema":{"type":"object","properties":{"name":{"type":"string"}},"required":["name"]}},
            {"name":"orch_stop","description":"Stop server","inputSchema":{"type":"object","properties":{"name":{"type":"string"}},"required":["name"]}},
            {"name":"orch_pool","description":"Active pool","inputSchema":{"type":"object"}},
            {"name":"orch_affinity","description":"Get best servers for a task type","inputSchema":{"type":"object","properties":{"task":{"type":"string"}},"required":["task"]}},
            {"name":"orch_smart_warm","description":"Pre-warm servers for a task","inputSchema":{"type":"object","properties":{"task":{"type":"string"}},"required":["task"]}},
            {"name":"orch_health","description":"Full health","inputSchema":{"type":"object"}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name",""); a = p.get("arguments",{})
        if not isinstance(a, dict):
            return {"jsonrpc":"2.0","id":rid,"error":{"code":-32602,"message":"arguments must be object"}}
        required = {"orch_warm":"name","orch_stop":"name","orch_affinity":"task","orch_smart_warm":"task"}.get(t)
        if required and not isinstance(a.get(required), str):
            return {"jsonrpc":"2.0","id":rid,"error":{"code":-32602,"message":f"{required} required string"}}
        if t == "orch_warm":
            ok = warm(a["name"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"ok":ok})}]}}
        elif t == "orch_stop":
            stop(a["name"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"ok":True})}]}}
        elif t == "orch_pool":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"pool":get_pool(),"ram":free_ram()})}]}}
        elif t == "orch_affinity":
            best = best_servers_for_task(a["task"], 5)
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"task":a["task"],"best_servers":best})}]}}
        elif t == "orch_smart_warm":
            warmed = smart_warm_for_task(a["task"])
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"task":a["task"],"warmed":warmed})}]}}
        elif t == "orch_health":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"pool_size":len(_pool),"ram_mb":free_ram(),"pool":get_pool()})}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    daemon_mode = "--daemon" in sys.argv
    log("Orchestrator Manager starting" + (" [daemon]" if daemon_mode else ""))
    ensure_registry()
    threading.Thread(target=pool_mgr, daemon=True).start()

    if daemon_mode:
        # Keep running as daemon, accepting stdin if available
        import select
        while True:
            try:
                if select.select([sys.stdin], [], [], 5)[0]:
                    l = sys.stdin.readline()
                    if not l.strip(): continue
                    try:
                        req = json.loads(l)
                        sys.stdout.write(json.dumps(handle(req)) + "\n")
                        sys.stdout.flush()
                    except Exception as e:
                        sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n")
                        sys.stdout.flush()
            except KeyboardInterrupt:
                break
            except:
                time.sleep(5)
    else:
        for l in sys.stdin:
            if not l.strip(): continue
            try: req=json.loads(l); sys.stdout.write(json.dumps(handle(req))+"\n"); sys.stdout.flush()
            except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
