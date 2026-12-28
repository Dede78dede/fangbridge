#!/usr/bin/env python3
"""R3: verify all mcp.json server paths exist. Report dead entries."""
import json
import os

cfg = json.load(open(os.path.expanduser("~/.deepseek/mcp.json")))
print("JSON valido: OK")
print("Top-level keys:", list(cfg.keys()))

servers = cfg.get("servers", {})
dead = []
active = []

for name, srv in servers.items():
    if not isinstance(srv, dict):
        dead.append((name, "NOT A DICT: " + str(srv)[:60]))
        continue
    disabled = srv.get("disabled", False)
    args = srv.get("args", [])
    if not disabled:
        active.append(name)
    if isinstance(args, list) and len(args) >= 2:
        fpath = args[1]
        if not os.path.exists(fpath):
            dead.append((name, fpath))
    elif "command" not in srv and "url" not in srv:
        dead.append((name, "NO command/url"))

print(f"\nServers totali: {len(servers)}")
print(f"Attivi (disabled false): {active}")

print("\n=== ENTRY MORTE O INVALIDE ===")
if not dead:
    print("  nessuna")
for name, detail in dead:
    print(f"  ❌ {name}: {detail}")
