#!/bin/bash
# FangBridge Digital Ocean Deployment
# Creates a $6/mo droplet with FangBridge pre-installed

echo "=== FangBridge Digital Ocean Deploy ==="
echo "1. Create droplet:"
echo "   doctl compute droplet create fangbridge-agent --image ubuntu-24-04 --size s-1vcpu-1gb --region nyc1 --ssh-keys ~/.ssh/id_rsa.pub"
echo ""
echo "2. SSH and install:"
echo "   ssh root@DROPLET_IP 'apt update && apt install -y python3 git && git clone https://github.com/Dede78dede/fangbridge-v4.git ~/.deepseek'"
echo ""
echo "3. Start services:"
echo "   ssh root@DROPLET_IP 'cd ~/.deepseek && python3 mcp-servers/fangbridge_websocket.py &'"
echo ""
echo "4. Connect from local:"
echo "   export REMOTE_WS=ws://DROPLET_IP:4202"
echo "   python3 ~/.deepseek/mcp-servers/fangbridge_tui_live.py"
