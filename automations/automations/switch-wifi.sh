#!/bin/bash
# FangBridge — Switch WiFi ↔ Hotspot
# Passa automaticamente tra WiFi e hotspot Redmi.
set -euo pipefail

HOTSPOT_SSID="Redmi Note 11"
HOTSPOT_CONN="Redmi-Hotspot"
WIFI_CONN="Dudiext2.4"

log() { echo "[$(date +%H:%M:%S)] $*"; }

hotspot_available() {
    nmcli -t -f SSID device wifi list 2>/dev/null | grep -qF "$HOTSPOT_SSID"
}

current_wifi() {
    nmcli -t -f NAME connection show --active 2>/dev/null | head -1
}

current=$(current_wifi)
log "Current: ${current:-none}"

if hotspot_available; then
    log "Hotspot $HOTSPOT_SSID available"
    if [ "$current" != "$HOTSPOT_CONN" ]; then
        log "Switching to hotspot..."
        nmcli connection up "$HOTSPOT_CONN" 2>/dev/null || log "Failed"
    else
        log "Already on hotspot"
    fi
else
    log "Hotspot not available"
    if [ "$current" != "$WIFI_CONN" ] && [ -n "$current" ]; then
        log "Switching to WiFi..."
        nmcli connection up "$WIFI_CONN" 2>/dev/null
    fi
fi

log "Done: $(current_wifi)"
