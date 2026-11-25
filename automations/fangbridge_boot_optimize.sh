#!/bin/bash
# FangBridge Boot Optimization — Execute now
set -e

echo "=== FANGBRIDGE BOOT OPTIMIZATION ==="

# 1. Disable unnecessary services
echo "1. Services..."
systemctl disable cups 2>/dev/null && echo "  cups disabled" || true
systemctl disable cups-browsed 2>/dev/null && echo "  cups-browsed disabled" || true
systemctl disable ModemManager 2>/dev/null && echo "  ModemManager disabled" || true
systemctl disable whoopsie 2>/dev/null || true
systemctl disable apport 2>/dev/null || true
systemctl disable avahi-daemon 2>/dev/null && echo "  avahi-daemon disabled" || true
echo "  ✅ Non-essential disabled"

# 2. FangBridge timers
echo "2. FangBridge timers..."
systemctl --user enable fangbridge-sentinel.timer 2>/dev/null || true
systemctl --user enable fangbridge-rule-learner.timer 2>/dev/null || true
systemctl --user enable fangbridge-jules-scheduler.timer 2>/dev/null || true
echo "  ✅ Timers enabled"

# 3. Kernel tuning
echo "3. Kernel..."
cat > /etc/sysctl.d/99-fangbridge.conf << EOF
vm.swappiness=5
vm.dirty_ratio=5
vm.dirty_background_ratio=2
vm.vfs_cache_pressure=50
vm.min_free_kbytes=65536
kernel.nmi_watchdog=0
EOF
sysctl -p /etc/sysctl.d/99-fangbridge.conf 2>/dev/null || true
echo "  ✅ Kernel tuned"

# 4. TTY auto-login
echo "4. TTY auto-login..."
mkdir -p /etc/systemd/system/getty@tty1.service.d
cat > /etc/systemd/system/getty@tty1.service.d/override.conf << EOF
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin utente --noclear %I \$TERM
Type=idle
EOF
systemctl daemon-reload
echo "  ✅ TTY1 auto-login configured"

# 5. Startup script
echo "5. Startup script..."
cat > /home/utente/.fangbridge_start.sh << 'SCRIPT'
#!/bin/bash
echo "FangBridge v4.10"
echo "RAM: $(free -h|grep Mem|awk '{print $7}') free"
export DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/1000/bus"
systemctl --user start fangbridge-gateway.service 2>/dev/null &
systemctl --user start fangbridge-memory.service 2>/dev/null &
sleep 2
echo "Gateway: $(systemctl --user is-active fangbridge-gateway.service 2>/dev/null||echo waiting)"
echo "Memory: $(systemctl --user is-active fangbridge-memory.service 2>/dev/null||echo waiting)"
SCRIPT
chmod +x /home/utente/.fangbridge_start.sh
echo "  ✅ Created"

# 6. .bashrc
echo "6. .bashrc..."
grep -q "fangbridge_start" /home/utente/.bashrc 2>/dev/null || echo '
if [ -z "$DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ]; then
    /home/utente/.fangbridge_start.sh
fi' >> /home/utente/.bashrc
echo "  ✅ Updated"

echo ""
echo "DONE. RAM: $(free -h|grep Mem|awk '{print $7}') free"
echo "Reboot with: sudo reboot"
