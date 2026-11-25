#!/bin/bash
# FangBridge — Ubuntu Lean Optimizer
# Azioni 1-4: swappiness + servizi + app + gnome-software
# Esegui: bash fangbridge-lean.sh
set -e

echo "╔══════════════════════════════════════╗"
echo "║  FangBridge Ubuntu Lean Optimizer   ║"
echo "╚══════════════════════════════════════╝"
echo ""

# ─── AZIONE 1: Swappiness ───
echo "[1/4] Setting vm.swappiness=10..."
sudo sysctl vm.swappiness=10
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-fangbridge.conf > /dev/null
echo "  ✅ swappiness = 10 (persistent)"

# ─── AZIONE 2: Disable useless services ───
echo "[2/4] Disabling 5 services..."
SERVICES="cups ModemManager colord switcheroo-control preload"
for svc in $SERVICES; do
    if systemctl is-active --quiet $svc 2>/dev/null; then
        sudo systemctl stop $svc 2>/dev/null
        sudo systemctl disable $svc 2>/dev/null
        echo "  ✅ $svc: stopped + disabled"
    else
        echo "  ⏭️  $svc: already inactive"
    fi
done

# ─── AZIONE 3: Remove heavy desktop apps ───
echo "[3/4] Removing heavy apps..."
APPS="evolution evolution-data-server evolution-ews evolution-plugins rhythmbox rhythmbox-plugins totem totem-plugins remmina transmission-gtk transmission-common yelp shotwell shotwell-common"
sudo apt-get remove -y $APPS 2>/dev/null
sudo apt-get autoremove -y 2>/dev/null
echo "  ✅ Heavy apps removed"

# ─── AZIONE 4: Remove gnome-software ───
echo "[4/4] Removing gnome-software..."
sudo apt-get remove -y gnome-software gnome-software-common gnome-software-plugin-deb gnome-software-plugin-fwupd 2>/dev/null
echo "  ✅ gnome-software removed"

# ─── VERIFICA ───
echo ""
echo "=== VERIFICA ==="
echo "Swappiness: $(sysctl vm.swappiness | awk '{print $3}')"
echo "RAM: $(free -h | grep Mem | awk '{print $3 "/" $2 " usati, " $7 " disponibili"}')"
echo "Services running: $(systemctl list-units --type=service --state=running --no-legend | wc -l)"
echo "Services enabled: $(systemctl list-unit-files --type=service --state=enabled --no-legend | wc -l)"
echo "Packages total: $(dpkg -l | grep '^ii' | wc -l)"
echo ""
echo "✅ FangBridge Lean complete!"
