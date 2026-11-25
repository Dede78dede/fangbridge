#!/bin/bash
# FangBridge — Avvia i 3 servizi autonomi in background
# Esegui: bash fangbridge-services.sh

echo "Starting FangBridge autonomous services..."

# Token Guardian (ogni 5 min)
nohup python3 ~/.deepseek/automations/token_guardian.py &
echo "  ✅ Token Guardian: PID $!"

# Memory Janitor (ogni ora) — via cron
(crontab -l 2>/dev/null; echo "0 * * * * python3 ~/.deepseek/mcp-servers/fangbridge_memory.py 2>&1 | grep -q 'memory_stats' && echo 'memory janitor ok' >> ~/.deepseek/logs/memory-janitor.log") | crontab -
echo "  ✅ Memory Janitor: cron hourly"

# System Sentinel (ogni 15 min) — via cron
# Usa fangbridge_diag per health check
(crontab -l 2>/dev/null; echo "*/15 * * * * python3 ~/.deepseek/mcp-servers/fangbridge_diag.py --diag 2>&1 >> ~/.deepseek/logs/system-sentinel.log") | crontab -
echo "  ✅ System Sentinel: cron every 15 min"

echo "Done. Check logs in ~/.deepseek/logs/"
