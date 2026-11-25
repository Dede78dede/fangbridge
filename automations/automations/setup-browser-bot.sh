#!/bin/bash
echo "Installing Playwright MCP + Telegram Bot..."
sudo npm install -g @playwright/mcp 2>/dev/null || echo "will use npx"
pip install python-telegram-bot 2>/dev/null || echo "skip telegram"
echo "Done. Next: configure BotFather token"
