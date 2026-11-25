#!/usr/bin/env python3
"""Rebuild Meta-Router registry from mcp.json. Threaded scan."""
import json, os, subprocess, concurrent.futures

cfg = json.load(open(os.path.expanduser("~/.deepseek/mcp.json")))
servers = cfg.get("servers", {})

def scan(name):
    srv = servers[name]
    if name == "timeouts":
        return (name, None)
    cmd = srv.get("command", "")
    args = srv.get("args", [])
    if cmd == "python3" and len(args) >= 1:
        fpath = args[0]                       # formato post-fix: args=[percorso]
    elif len(args) >= 2:
        fpath = args[1]                       # formato legacy: args=[python3, percorso]
    else:
        return (name, None)
    if fpath.startswith("~"):
        fpath = os.path.expanduser(fpath)
    if not os.path.exists(fpath):
        return (name, None)
    payload = '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}\n'
    try:
        r = subprocess.run(["python3", fpath], input=payload,
                          capture_output=True, text=True, timeout=10)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp and "tools" in resp["result"]:
                    tools = resp["result"]["tools"]
                    return (name, {"path": fpath,
                                   "tools": {t["name"]: t.get("description", "")[:100] for t in tools}})
            except: pass
    except: pass
    return (name, None)

with concurrent.futures.ThreadPoolExecutor(max_workers=15) as ex:
    results = list(ex.map(scan, list(servers.keys())))

registry = {name: data for name, data in results if data is not None}
out = os.path.expanduser("~/.deepseek/data/meta_registry.json")
json.dump(registry, open(out, "w"), indent=2)
total_tools = sum(len(v["tools"]) for v in registry.values())
print(f"Registry: {len(registry)} server, {total_tools} tool")
print("web-utils presente:", "fangbridge-web-utils" in registry)
