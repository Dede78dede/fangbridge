#!/bin/bash
# FangBridge — USB Tethering Setup
set -euo pipefail
echo "=== USB Tethering Setup ==="
echo "Collega il telefono con cavo USB e attiva 'USB Tethering'"
echo ""
echo "Interfacce attuali:"
nmcli device status 2>/dev/null | grep -E "DEVICE|ethernet|usb" || echo "  (nessuna)"
echo ""
echo "Creazione profilo..."
nmcli connection add type ethernet con-name "USB-Tethering" ifname "*" ipv4.method auto ipv6.method auto connection.autoconnect yes 2>/dev/null && echo "Profilo creato" || echo "Profilo già esistente"
echo ""
echo "Setup completato. Verifica: nmcli connection show --active"
