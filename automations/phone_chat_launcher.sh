#!/bin/bash
# FangBridge Phone Chat — Auto-launcher with notification
# Runs at TUI startup (from pre-turn hook) or manually

LOCKFILE="$HOME/.deepseek/data/.phone_chat.lock"
URLFILE="$HOME/Scrivania/phone-chat-url.txt"

# Already running? Skip
if [ -f "$LOCKFILE" ]; then
    PID=$(cat "$LOCKFILE")
    if kill -0 "$PID" 2>/dev/null; then
        exit 0  # Already running
    fi
fi

# Start API server on :4201 (use different port to avoid conflicts)
pkill -f "fangbridge2api.py" 2>/dev/null
sleep 1
python3 ~/.deepseek/mcp-servers/fangbridge2api.py --port 4201 &
API_PID=$!
sleep 2

# Verify server
if ! curl -s http://localhost:4201/health > /dev/null 2>&1; then
    echo "❌ API server failed to start"
    exit 1
fi

# Start ngrok
ngrok http 4201 > /dev/null 2>&1 &
NGROK_PID=$!
sleep 4

# Get the public URL
NGROK_URL=$(curl -s http://localhost:4040/api/tunnels 2>/dev/null | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    print(data['tunnels'][0]['public_url'])
except: print('unknown')
")

if [ "$NGROK_URL" = "unknown" ]; then
    echo "❌ Ngrok failed"
    exit 1
fi

# Save URL to desktop file
echo "$NGROK_URL/chat.html" > "$URLFILE"
echo "$NGROK_URL/dashboard.html" >> "$URLFILE"

# Save lock
echo "$API_PID" > "$LOCKFILE"

# Desktop notification
notify-send "🔄 FangBridge Phone Chat" "Chat: $NGROK_URL/chat.html
Dashboard: $NGROK_URL/dashboard.html" --icon=phone --urgency=normal

# Also print to terminal
echo ""
echo "📱 Phone Chat: $NGROK_URL/chat.html"
echo "📊 Dashboard:  $NGROK_URL/dashboard.html"
echo "💾 URL salvato in: $URLFILE"
