#!/bin/bash
# FangBridge — Health Check
# Controlla RAM e disco, avvisa se critici.
# Da eseguire via cron_schedule o hook post-turn.

set -euo pipefail

LOG="$HOME/.deepseek/logs/health-check.log"
mkdir -p "$(dirname "$LOG")"

RAM_AVAIL=$(awk '/MemAvailable/ {printf "%d", $2/1024}' /proc/meminfo)
DISK_PCT=$(df /home | awk 'NR==2 {printf "%d", $5}' | tr -d '%')

WARN=0
echo "[$(date -Iseconds)] RAM=${RAM_AVAIL}MB DISK=${DISK_PCT}%" >> "$LOG"

if [ "$RAM_AVAIL" -lt 200 ]; then
    echo "  ⚠ CRITICAL: RAM libera < 200MB (${RAM_AVAIL}MB)" >> "$LOG"
    WARN=1
fi

if [ "$DISK_PCT" -gt 90 ]; then
    echo "  ⚠ CRITICAL: Disco > 90% (${DISK_PCT}%)" >> "$LOG"
    WARN=1
fi

if [ "$WARN" -eq 1 ]; then
    notify-send -u critical "FangBridge Health Alert" "RAM: ${RAM_AVAIL}MB | Disk: ${DISK_PCT}%" 2>/dev/null || true
fi

exit 0
