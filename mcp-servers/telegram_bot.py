# mypy: ignore-errors
#!/usr/bin/env python3
"""Telegram Bot MCP — ricevi comandi e invia notifiche via Telegram."""
import json, sys, os, asyncio, threading
os.environ["FANGBRIDGE_TRUST"] = "remote"  # canale remoto (telefono)

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
ALLOWED_USERS = os.environ.get("TELEGRAM_ALLOWED_USERS", "").split(",")  # chat_id

if not TOKEN:
    print("[telegram] TELEGRAM_BOT_TOKEN not set — bot disabled", file=sys.stderr)
    # Still respond to MCP with status
else:
    try:
        from telegram import Update
        from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
        TELEGRAM_AVAILABLE = True
    except ImportError:
        print("[telegram] python-telegram-bot not installed — run: pip install python-telegram-bot", file=sys.stderr)
        TELEGRAM_AVAILABLE = False

bot = None
pending_messages = []

def start_bot():
    global bot
    if not TOKEN or not TELEGRAM_AVAILABLE:
        return
    try:
        bot = Application.builder().token(TOKEN).build()
        threading.Thread(target=lambda: bot.run_polling(), daemon=True).start()
        print(f"[telegram] Bot started", file=sys.stderr)
    except Exception as e:
        print(f"[telegram] Bot start error: {e}", file=sys.stderr)

if TOKEN and TELEGRAM_AVAILABLE:
    start_bot()

def send_message(chat_id: str, text: str) -> bool:
    """Invia un messaggio Telegram. Usa asyncio in thread separato."""
    if not bot:
        return False
    try:
        async def _send():
            await bot.bot.send_message(chat_id=chat_id, text=text[:4000])
        loop = asyncio.new_event_loop()
        loop.run_until_complete(_send())
        loop.close()
        return True
    except Exception as e:
        print(f"[telegram] Send error: {e}", file=sys.stderr)
        return False

def handle_request(request: dict) -> dict:
    method = request.get("method", "")
    rid = request.get("id", 0)
    
    if method == "tools/list":
        tools = [
            {"name": "telegram_send", "description": "Send a message via Telegram bot", "inputSchema": {"type": "object", "properties": {"chat_id": {"type": "string"}, "text": {"type": "string"}}, "required": ["chat_id", "text"]}},
            {"name": "telegram_status", "description": "Check Telegram bot status", "inputSchema": {"type": "object"}},
        ]
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": tools}}
    
    elif method == "tools/call":
        params = request.get("params", {})
        tool = params.get("name", "")
        args = params.get("arguments", {})
        
        if tool == "telegram_send":
            ok = send_message(args.get("chat_id", ""), args.get("text", ""))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps({"sent": ok, "bot_active": bool(bot)})}]}}
        
        elif tool == "telegram_status":
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps({
                "token_configured": bool(TOKEN),
                "telegram_available": TELEGRAM_AVAILABLE,
                "bot_active": bool(bot),
                "allowed_users": ALLOWED_USERS,
            })}]}}
    
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Not found"}}

def main():
    if not TOKEN:
        print("[telegram] Idle — set TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_USERS in env", file=sys.stderr)
    for line in sys.stdin:
        if not line.strip(): continue
        try:
            req = json.loads(line)
            resp = handle_request(req)
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}}) + "\n")
            sys.stdout.flush()

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle_request)
