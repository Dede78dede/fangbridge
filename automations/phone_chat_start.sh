#!/bin/bash
# FangBridge Phone Chat — auto-start
# Launches API server on :4201 + ngrok tunnel

echo "🔄 Starting FangBridge Phone Chat..."

# Kill any stale processes
pkill -f "fangbridge2api.py" 2>/dev/null
sleep 1

# Start API server
python3 ~/.deepseek/mcp-servers/fangbridge2api.py --port 4201 &
sleep 2

# Verify
if curl -s http://localhost:4201/health > /dev/null 2>&1; then
    echo "✅ API server: online (:4201)"
else
    echo "❌ API server failed"
    exit 1
fi

# Start ngrok
ngrok http 4201 &
sleep 3

# Show URL
NGROK_URL=$(curl -s http://localhost:4040/api/tunnels 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['tunnels'][0]['public_url'])")
echo ""
echo "📱 Phone: $NGROK_URL/chat.html"
echo "📊 Dashboard: $NGROK_URL/dashboard.html"
echo ""
echo "Share this URL with your phone. Ctrl+C to stop."
wait
