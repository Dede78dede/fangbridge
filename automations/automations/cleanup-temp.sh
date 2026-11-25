#!/bin/bash
# FangBridge — Cleanup Temp
# Pulisce cache e file temporanei.
# Da eseguire giornalmente.

set -euo pipefail

LOG="$HOME/.deepseek/logs/cleanup.log"
mkdir -p "$(dirname "$LOG")"

echo "[$(date -Iseconds)] cleanup start" >> "$LOG"

# Cache pip
if [ -d "$HOME/.cache/pip" ]; then
    find "$HOME/.cache/pip" -type f -atime +30 -delete 2>/dev/null || true
    echo "  pip cache cleaned" >> "$LOG"
fi

# Thumbnails vecchie (> 30 giorni)
if [ -d "$HOME/.cache/thumbnails" ]; then
    find "$HOME/.cache/thumbnails" -type f -atime +30 -delete 2>/dev/null || true
    echo "  old thumbnails cleaned" >> "$LOG"
fi

# File .crdownload (download Chrome interrotti)
find "$HOME/Scaricati" -name "*.crdownload" -type f -mtime +7 -delete 2>/dev/null || true
echo "  stale crdownload cleaned" >> "$LOG"

# Log vecchi (> 60 giorni)
find "$HOME/.deepseek/logs" -name "*.log" -type f -mtime +60 -delete 2>/dev/null || true
echo "  old logs cleaned" >> "$LOG"

echo "[$(date -Iseconds)] cleanup end" >> "$LOG"

exit 0
