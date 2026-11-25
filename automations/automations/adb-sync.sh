#!/bin/bash
# FangBridge — ADB Sync
# Sincronizza foto e screenshot dal telefono al PC
set -euo pipefail

if ! adb devices 2>/dev/null | grep -q "device$"; then
    echo "ADB non connesso"
    exit 1
fi

log() { echo "  $*"; }

# Foto da Camera
PHONE_DCIM="/sdcard/DCIM/Camera"
PC_DCIM="$HOME/Immagini/Phone"
if adb shell "[ -d \"$PHONE_DCIM\" ]" 2>/dev/null; then
    mkdir -p "$PC_DCIM"
    COUNT=0
    adb shell "ls \"$PHONE_DCIM\"" 2>/dev/null | while read f; do
        if [ ! -f "$PC_DCIM/$f" ]; then
            adb pull "$PHONE_DCIM/$f" "$PC_DCIM/" 2>/dev/null && COUNT=$((COUNT+1))
        fi
    done
    log "$COUNT foto sincronizzate"
fi

# Screenshots
PHONE_SS="/sdcard/Pictures/Screenshots"
PC_SS="$HOME/Immagini/Screenshots"
if adb shell "[ -d \"$PHONE_SS\" ]" 2>/dev/null; then
    mkdir -p "$PC_SS"
    COUNT=0
    adb shell "ls \"$PHONE_SS\"" 2>/dev/null | while read f; do
        if [ ! -f "$PC_SS/$f" ]; then
            adb pull "$PHONE_SS/$f" "$PC_SS/" 2>/dev/null && COUNT=$((COUNT+1))
        fi
    done
    log "$COUNT screenshots sincronizzati"
fi

echo "Sync completato"
