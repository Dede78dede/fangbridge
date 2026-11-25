#!/bin/bash
# Auto-start FangBridge2API on port 4200
if ! pgrep -f "fangbridge2api.py" > /dev/null; then
    python3 ~/.deepseek/mcp-servers/fangbridge2api.py --port 4200 &
    echo "[fangbridge2api] Started on :4200"
fi
