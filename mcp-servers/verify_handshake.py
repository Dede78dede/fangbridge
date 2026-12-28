#!/usr/bin/env python3
"""Verifica handshake sui server refactored: initialize deve rispondere."""
import json
import os
import subprocess

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
SAMPLE = ["fangbridge_audit.py", "fangbridge_android.py", "claw_dbus.py",
          "fangbridge_sympy.py", "fangbridge_websearch.py", "fangbridge_health.py",
          "fangbridge_it_en_dict.py", "fangbridge_google.py"]

ok = fail = 0
for f in SAMPLE:
    p = os.path.join(BASE, f)
    lines = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                    "clientInfo": {"name": "t", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    payload = "".join(json.dumps(l) + "\n" for l in lines)
    try:
        r = subprocess.run(["python3", p], input=payload, capture_output=True,
                           text=True, timeout=15,
                           env=dict(os.environ, PYTHONWARNINGS="ignore"))
    except subprocess.TimeoutExpired:
        print("FAIL %s: TIMEOUT" % f)
        fail += 1
        continue
    init_ok = False
    tools_ok = False
    n_tools = 0
    for line in (r.stdout or "").splitlines():
        try:
            resp = json.loads(line)
        except json.JSONDecodeError:
            continue
        if resp.get("id") == 1 and "result" in resp and "protocolVersion" in resp.get("result", {}):
            init_ok = True
        if resp.get("id") == 2 and "result" in resp and "tools" in resp.get("result", {}):
            tools_ok = True
            n_tools = len(resp["result"]["tools"])
    if init_ok and tools_ok:
        print("PASS %s: handshake OK, %d tools" % (f, n_tools))
        ok += 1
    else:
        print("FAIL %s: init=%s tools=%s err=%s" % (f, init_ok, tools_ok, (r.stderr or r.stdout or "")[:80]))
        fail += 1

print("\nPASS=%d FAIL=%d su %d" % (ok, fail, len(SAMPLE)))
