#!/bin/bash
# FangBridge — System Snapshot
# Cattura uno snapshot dello stato sistema per confronti.
# Da eseguire su richiesta o via hook.

set -euo pipefail

SNAP_DIR="$HOME/.deepseek/snapshots/system"
mkdir -p "$SNAP_DIR"

TIMESTAMP=$(date +%Y%m%d-%H%M%S)
SNAP_FILE="$SNAP_DIR/snapshot-${TIMESTAMP}.txt"

{
    echo "=== FangBridge System Snapshot ==="
    echo "Timestamp: $(date -Iseconds)"
    echo "Hostname: $(hostname)"
    echo ""
    echo "--- Uptime ---"
    uptime
    echo ""
    echo "--- RAM ---"
    free -h
    echo ""
    echo "--- Disk ---"
    df -h /home
    echo ""
    echo "--- CPU ---"
    lscpu | grep -E "^CPU\(s\)|Model name"
    echo ""
    echo "--- Load ---"
    cat /proc/loadavg
    echo ""
    echo "--- Processes ---"
    ps aux --no-headers | wc -l
    echo "total processes"
    echo ""
    echo "--- Network ---"
    ip -brief addr 2>/dev/null || ifconfig 2>/dev/null || echo "network info unavailable"
    echo ""
    echo "--- Systemd timers ---"
    systemctl --user list-timers --no-pager --no-legend 2>/dev/null || echo "no user timers"
    echo ""
    echo "--- DeepSeek config ---"
    sha256sum "$HOME/.deepseek/config.toml" "$HOME/.deepseek/mcp.json" 2>/dev/null
} > "$SNAP_FILE"

echo "Snapshot saved: $SNAP_FILE ($(wc -c < "$SNAP_FILE") bytes)"

# Mantieni solo ultimi 30 snapshot
ls -t "$SNAP_DIR"/snapshot-*.txt 2>/dev/null | tail -n +31 | xargs -r rm

exit 0
