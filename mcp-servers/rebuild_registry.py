#!/usr/bin/env python3
"""Explicit, deterministic Meta-Router registry builder (vNext R2).

Runtime discovery is read-only; this is the single explicit writer. It probes
command+args as configured (python/binary/npx/external), uses strict MCP
lifecycle and bounded subprocesses, and writes atomically.
"""
import argparse, concurrent.futures, hashlib, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fangbridge_proc import run_bounded

PAYLOAD = "\n".join(json.dumps(x) for x in (
    {"jsonrpc":"2.0","id":1,"method":"initialize","params":{
        "protocolVersion":"2024-11-05","capabilities":{},
        "clientInfo":{"name":"fangbridge-registry-builder","version":"1"}}},
    {"jsonrpc":"2.0","method":"notifications/initialized","params":{}},
    {"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},
)) + "\n"

def invocation(srv):
    cmd, args = srv.get("command"), srv.get("args") or []
    if not isinstance(cmd,str) or not cmd or not isinstance(args,list): return None
    return [os.path.expanduser(cmd)] + [os.path.expanduser(str(a)) for a in args]

def scan(item):
    name, srv = item
    if name == "timeouts" or not isinstance(srv,dict): return name, None
    argv = invocation(srv)
    if not argv: return name, None
    env = dict(os.environ)
    if isinstance(srv.get("env"),dict): env.update(srv["env"])
    r = run_bounded(argv, timeout=10, input_text=PAYLOAD, env=env, output_cap=1_000_000)
    for line in r["stdout"].splitlines():
        try: resp=json.loads(line)
        except Exception: continue
        if resp.get("id")==2 and isinstance(resp.get("result",{}).get("tools"),list):
            tools={t["name"]:str(t.get("description",""))[:100]
                   for t in resp["result"]["tools"] if isinstance(t,dict) and t.get("name")}
            entry={"command":argv[0],"args":argv[1:],
                   "tools":{k:tools[k] for k in sorted(tools)}}
            if argv[0].endswith("python3") and len(argv)>1: entry["path"]=argv[1]
            return name, entry
    return name, None

def canonical_hash(registry):
    payload=json.dumps(registry,sort_keys=True,separators=(",",":")).encode()
    return hashlib.sha256(payload).hexdigest()

def build(config_path, workers=4):
    with open(config_path) as f: cfg=json.load(f)
    servers=cfg.get("servers",{})
    if not isinstance(servers,dict): raise ValueError("servers must be object")
    workers=max(1,min(4,int(workers)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        results=list(ex.map(scan,sorted(servers.items())))
    return {name:data for name,data in sorted(results) if data is not None}

def write_atomic(path, registry):
    directory=os.path.dirname(os.path.abspath(path)); os.makedirs(directory,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".meta_registry.",dir=directory)
    try:
        with os.fdopen(fd,"w") as f:
            json.dump(registry,f,indent=2,sort_keys=True); f.write("\n"); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument("--config",default=os.path.expanduser("~/.deepseek/mcp.json"))
    ap.add_argument("--out",default=os.path.expanduser("~/.deepseek/data/meta_registry.json"))
    ap.add_argument("--workers",type=int,default=4)
    a=ap.parse_args(argv)
    registry=build(a.config,a.workers); write_atomic(a.out,registry)
    print(f"Registry: {len(registry)} server, {sum(len(v['tools']) for v in registry.values())} tool")
    print("canonical_sha256:",canonical_hash(registry))
    return 0
if __name__=="__main__": raise SystemExit(main())
