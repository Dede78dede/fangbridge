#!/bin/bash
# FangBridge — Connect All
# Sfrutta tutti i canali di connettività PC ↔ Redmi
set -euo pipefail

DEVICE_NAME="Redmi Note 11 Pro 5G"
BT_MAC="D8:32:E3:B6:82:9E"
KDE_ID="a62cdb6f81f54b9ca0fd9d7fe11f2571"
HOTSPOT_SSID="Redmi Note 11"
SHARED_DIR="$HOME/PhoneShared"

log() { echo "[$(date +%H:%M:%S)] $*"; }
ok() { echo "  OK $*"; }
fail() { echo "  NO $*"; }

export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"

# 1. WiFi Hotspot
log "1. WiFi Hotspot"
CURRENT=$(nmcli -t -f NAME connection show --active 2>/dev/null | head -1)
if echo "$CURRENT" | grep -qi redmi; then
    ok "Già connesso ($CURRENT)"
else
    if nmcli -t -f SSID device wifi list 2>/dev/null | grep -qF "$HOTSPOT_SSID"; then
        nmcli device wifi connect "$HOTSPOT_SSID" 2>/dev/null && ok "Connesso a $HOTSPOT_SSID" || fail "Connessione fallita"
    else
        fail "Hotspot non visibile"
    fi
fi

# 2. Bluetooth
log "2. Bluetooth"
if bluetoothctl info "$BT_MAC" 2>/dev/null | grep -q "Connected: yes"; then
    ok "BT già connesso"
else
    bluetoothctl connect "$BT_MAC" 2>/dev/null && ok "BT connesso" || fail "BT non disponibile"
fi

# 3. ADB Wireless
log "3. ADB Wireless"
GATEWAY=$(nmcli device show wlp2s0 2>/dev/null | grep IP4.GATEWAY | awk '{print $2}')
if [ -n "$GATEWAY" ]; then
    if adb devices 2>/dev/null | grep -q "$GATEWAY"; then
        ok "ADB connesso a $GATEWAY"
    else
        adb connect "$GATEWAY:5555" 2>/dev/null && ok "ADB connesso" || fail "ADB: attiva debug wireless sul telefono"
    fi
else
    fail "Nessun gateway"
fi

# 4. KDEConnect
log "4. KDEConnect"
if pgrep -x kdeconnectd >/dev/null; then
    if kdeconnect-cli --list-devices 2>/dev/null | grep -q "$DEVICE_NAME"; then
        ok "Connesso a $DEVICE_NAME"
    else
        fail "Non trovato"
    fi
else
    fail "kdeconnectd non in esecuzione"
fi

# 5. Cartella condivisa
log "5. Cartella condivisa"
mkdir -p "$SHARED_DIR"
kdeconnect-cli --device "$KDE_ID" --share "$SHARED_DIR" 2>/dev/null && ok "Cartella $SHARED_DIR condivisa" || fail "Condivisione fallita"

echo ""
log "Canali attivi:"
nmcli -t -f DEVICE,TYPE,STATE,CONNECTION device status 2>/dev/null | grep -v "lo\|p2p"

echo ""
log "Cartella condivisa: $SHARED_DIR"
log "Per sfogliare file telefono: app KDEConnect sul telefono → Sfoglia dispositivo"
