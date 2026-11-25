#!/bin/bash
# FangBridge — Phone Status (via ADB)
set -euo pipefail

echo "=== $(adb shell getprop ro.product.model 2>/dev/null) ==="

# Sistema
echo "Sistema: Android $(adb shell getprop ro.build.version.release) (SDK $(adb shell getprop ro.build.version.sdk))"

# Batteria
BATT=$(adb shell dumpsys battery 2>/dev/null)
LEVEL=$(echo "$BATT" | grep "level:" | awk '{print $2}')
TEMP=$(echo "$BATT" | grep "temperature:" | awk '{print $2}')
echo "Batteria: ${LEVEL}% (${TEMP}°C)"

# Storage
echo "Storage:"
adb shell df -h /data /sdcard 2>/dev/null | grep -v "^Filesystem" | while read fs size used avail pct mnt; do
    echo "  $mnt: $used / $size ($pct)"
done

# RAM
echo "RAM:"
adb shell free -h 2>/dev/null | grep Mem | awk '{print "  Totale: "$2"  Usata: "$3"  Libera: "$4}'

# Rete
echo "Rete telefono:"
IP=$(adb shell ip -brief addr show wlan0 2>/dev/null | awk '{print $3}')
echo "  IP WiFi: ${IP:-N/A}"

echo "Processi: $(adb shell ps -A 2>/dev/null | wc -l)"
