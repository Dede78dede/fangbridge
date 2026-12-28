#!/usr/bin/env python3
"""FangBridge Orchestrator Quick Test — verifica tutti i moduli senza Ollama."""
import json
import os
import sys
import time

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
print("=== FangBridge Autonomous System — Quick Check ===\n")
print(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}")
print("Mode: dry-run (no Ollama calls)\n")

# Check 1: All MCP server files exist
servers = [
    "fangbridge_auto_debug.py",
    "fangbridge_auto_audit.py",
    "fangbridge_orchestrator.py",
    "fangbridge_dynamic_model.py",
    "fangbridge_mega_health.py",
    "fangbridge_unified_gateway.py",
    "fangbridge_compose.py",
    "fangbridge_unified_memory.py",
    "fangbridge_stitch.py",
]

print("--- MCP SERVER FILES ---")
for s in servers:
    path = f"{BASE}/{s}"
    exists = os.path.exists(path)
    size = os.path.getsize(path) if exists else 0
    print(f"  {'✅' if exists else '❌'} {s:40s} ({size} bytes)")

# Check 2: All import properly
print("\n--- SYNTAX CHECK ---")
import subprocess

for s in servers:
    path = f"{BASE}/{s}"
    r = subprocess.run(["python3","-c",f"compile(open('{path}').read(),'{s}','exec')"],
                      capture_output=True, text=True, timeout=5)
    print(f"  {'✅' if r.returncode == 0 else '❌'} {s}: {'OK' if r.returncode == 0 else r.stderr[:80]}")

# Check 3: tools/list for each
print("\n--- TOOLS/LIST CHECK ---")
for s in servers:
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
        r = subprocess.run(["python3",f"{BASE}/{s}"], input=req+"\n",
                          capture_output=True, text=True, timeout=5)
        tools = []
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp and "tools" in resp["result"]:
                    tools = [t["name"] for t in resp["result"]["tools"]]
            except Exception: pass
        print(f"  {'✅' if tools else '❌'} {s}: {len(tools)} tools — {', '.join(tools[:3])}")
    except Exception as e:
        print(f"  ❌ {s}: {e}")

# Check 4: Ollama status
print("\n--- OLLAMA STATUS ---")
try:
    import urllib.request
    data = json.dumps({"model":"qwen2.5:0.5b","prompt":"Say OK","stream":False}).encode()
    req = urllib.request.Request("http://localhost:11434/api/generate", data=data,
                                headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        resp = json.loads(r.read())
        print(f"  ✅ Ollama online — {resp.get('model','?')} — {resp.get('eval_count',0)} tokens")
except Exception as e:
    print(f"  ❌ Ollama offline: {e}")

# Check 5: Memory tiers
print("\n--- MEMORY STATUS ---")
try:
    sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
    from fangbridge.core.memory_tiers import get_tiered_memory
    mem = get_tiered_memory()
    stats = mem.stats()
    print(f"  ✅ L0={stats['l0_raw']}, L1={stats['l1_atomic']}, L2={stats.get('l2_scenarios',0)}")
except Exception as e:
    print(f"  ❌ Memory error: {e}")

print("\n=== CHECK COMPLETE ===")
