#!/bin/bash
# FangBridge Phase A — Pulizia sistema
# Eseguire con: sudo bash phaseA-cleanup.sh
set -euo pipefail

echo "=== FangBridge Phase A Cleanup ==="
echo ""

# A.1 — Rimuovi vecchi kernel
echo "[A.1] Rimozione 18 pacchetti kernel obsoleti..."
apt-get purge -y \
  linux-headers-6.17.0-22 \
  linux-headers-6.17.0-22-generic \
  linux-image-6.14.0-15-generic \
  linux-image-6.14.0-23-generic \
  linux-image-6.14.0-24-generic \
  linux-image-6.14.0-37-generic \
  linux-image-6.17.0-14-generic \
  linux-image-6.17.0-22-generic \
  linux-modules-6.14.0-15-generic \
  linux-modules-6.14.0-23-generic \
  linux-modules-6.14.0-24-generic \
  linux-modules-6.14.0-37-generic \
  linux-modules-6.17.0-14-generic \
  linux-modules-6.17.0-22-generic \
  linux-modules-extra-6.14.0-15-generic \
  linux-modules-extra-6.14.0-23-generic \
  linux-modules-extra-6.14.0-24-generic \
  linux-modules-extra-6.14.0-37-generic
update-grub
echo "  ✓ Kernel cleanup done"

# A.2 — Disattiva servizi non necessari
echo "[A.2] Disattivazione servizi..."
systemctl disable --now postfix 2>/dev/null || echo "  postfix già disattivato"
systemctl disable --now cups-browsed 2>/dev/null || echo "  cups-browsed già disattivato"
systemctl disable --now avahi-daemon 2>/dev/null || echo "  avahi-daemon già disattivato"
echo "  ✓ Servizi disattivati"

# A.3 — Rimuovi GSConnect (duplicato KDEConnect)
echo "[A.3] Rimozione GSConnect..."
apt-get purge -y gnome-shell-extension-gsconnect 2>/dev/null || echo "  GSConnect non presente"
echo "  ✓ GSConnect rimosso"

echo ""
echo "=== Cleanup completato ==="
echo "Riavvia la sessione GNOME per applicare i cambiamenti (Alt+F2, r)."
