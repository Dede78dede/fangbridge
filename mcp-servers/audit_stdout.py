#!/usr/bin/env python3
"""R4: audit stdout/stderr of active servers. Stdout must be ONLY JSON-RPC."""
import json, subprocess, os

SERVERS = {
    "llm-gateway": "/home/utente/.deepseek/mcp-servers/llm_gateway.py",
    "fangbridge-meta-router": "/home/utente/.deepseek/mcp-servers/fangbridge_meta_router.py",
}

for name, path in SERVERS.items():
    payload = '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}\n'
    try:
        r = subprocess.run(["python3", path], input=payload,
                          capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        print(f"{name}: TIMEOUT (bloccato — probabilmente non legge stdin)")
        continue
    
    stdout_lines = [l for l in r.stdout.strip().split("\n") if l.strip()]
    non_json = []
    json_ok = 0
    for l in stdout_lines:
        try:
            resp = json.loads(l)
            if "jsonrpc" in resp:
                json_ok += 1
            else:
                non_json.append(l[:80])
        except:
            non_json.append(l[:80])
    
    print(f"=== {name} ===")
    print(f"  stdout: {len(stdout_lines)} righe, {json_ok} JSON-RPC valide")
    if non_json:
        print(f"  ❌ NON-JSON su stdout: {non_json}")
    else:
        print(f"  ✅ stdout pulito (solo JSON-RPC)")
    if r.stderr.strip():
        print(f"  stderr (ok se banner/log): {r.stderr.strip().splitlines()[0][:80]}")
