#!/bin/bash
# Pre-turn FangBridge hook — injects system status into TUI context.
# Runs BEFORE every LLM turn. 0 pay token.
# Output is injected into the conversation as a system message.

STATUS=$(python3 -c "
import json, sys, os, subprocess, time, urllib.request
SRC = os.path.expanduser('~/.deepseek/src')
sys.path.insert(0, SRC)

# Quick status (no heavy imports)
try:
    mcp = json.load(open(os.path.expanduser('~/.deepseek/mcp.json')))
    servers = sum(1 for v in mcp.get('servers',{}).values() if isinstance(v,dict) and v.get('enabled',True))
except: servers = '?'

try:
    from fangbridge.core.memory_tiers import get_tiered_memory
    stats = get_tiered_memory().stats()
except: stats = {}

try:
    rm = subprocess.run('free -m | grep Mem | awk \"{print \$3\"/\"\$2}\"',
                       shell=True, capture_output=True, text=True).stdout.strip()
except: rm = '?'

print(json.dumps({
    'fangbridge':'8.2.0',
    'mcp_servers':servers,
    'memory_tiers':stats,
    'ram_mb':rm,
    'token_saving':'~90% vs cloud',
    'ollama_models':sum(1 for _ in []),  # placeholder
}))
")

echo "FANG_STATUS: $STATUS"
