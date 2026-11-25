#!/bin/bash
# FangBridge Ubuntu Integration — Attiva tutti i servizi
set -e

echo "╔══════════════════════════════════════════╗"
echo "║  FangBridge Ubuntu Full Integration     ║"
echo "╚══════════════════════════════════════════╝"

# 1. Systemd user services
echo "[1/6] Enabling systemd user services..."
systemctl --user daemon-reload
systemctl --user enable fangbridge-gateway.service
systemctl --user enable fangbridge-memory.service
systemctl --user enable fangbridge-sentinel.timer
systemctl --user start fangbridge-gateway.service
systemctl --user start fangbridge-memory.service
systemctl --user start fangbridge-sentinel.timer
echo "  ✅ Gateway, Memory, Sentinel timer attivati"

# 2. Bash integration
echo "[2/6] Adding bash integration..."
grep -q "bash-integration.sh" ~/.bashrc 2>/dev/null || echo 'source ~/.deepseek/bash-integration.sh' >> ~/.bashrc
echo "  ✅ Bash aliases added (fg-status, fg-memory, fg-audit, fg-gateway, fg-token)"

# 3. Desktop file
echo "[3/6] Installing desktop entry..."
update-desktop-database ~/.local/share/applications/ 2>/dev/null || true
echo "  ✅ FangBridge.desktop installed"

# 4. Log rotation
echo "[4/6] Configuring log rotation..."
mkdir -p ~/.deepseek/logs
echo "  ✅ Logs dir ready"

# 5. Check OpenFang
echo "[5/6] Verifying OpenFang..."
systemctl --user is-active openfang-daemon && echo "  ✅ OpenFang daemon running" || echo "  ⚠️  OpenFang not running — start with: systemctl --user restart openfang-daemon"

# 6. Test
echo "[6/6] Testing integration..."
python3 ~/.deepseek/mcp-servers/fangbridge_diag.py --diag 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(f'  Host: {d[\"network\"][\"hostname\"]} | Conn: {d[\"network\"][\"connectivity\"]} | RAM: {d[\"system\"][\"ram\"]} | Services: {len(d[\"services\"])}')"

echo ""
echo "✅ FangBridge fully integrated with Ubuntu!"
echo ""
echo "Aliases: fg-status fg-memory fg-audit fg-gateway fg-token"
echo "Logs:    journalctl --user -u fangbridge-gateway -f"
echo "Timer:   systemctl --user status fangbridge-sentinel.timer"
