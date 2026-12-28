# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Telegram Gateway — Bridge Telegram bot to FangBridge MCP.
Inspired by ZeroClaw multi-channel architecture.
Zero deps, Python stdlib + urllib for Telegram API.
"""

import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

from fangbridge_rate_limiter import rate_check

os.environ["FANGBRIDGE_TRUST"] = "remote"  # canale remoto (telefono)

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
BASE = os.path.expanduser("~/.deepseek/mcp-servers")
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")

_last_update_id = 0
_pending_commands: list[str] = []
_lock = threading.Lock()


def telegram_api(method, params=None):
    """Call Telegram Bot API."""
    if not TELEGRAM_BOT_TOKEN:
        return {"ok": False, "error": "TELEGRAM_BOT_TOKEN not set"}
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/{method}"
    if params:
        data = json.dumps(params).encode()
        req = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"}
        )
    else:
        req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"ok": False, "error": str(e)}


def poll_telegram():
    """Background: poll Telegram for new messages."""
    global _last_update_id, _pending_commands
    if not TELEGRAM_BOT_TOKEN:
        return
    params = (
        {"timeout": 30, "offset": _last_update_id + 1}
        if _last_update_id
        else {"timeout": 30}
    )
    result = telegram_api("getUpdates", params)
    if result.get("ok"):
        for update in result["result"]:
            _last_update_id = max(_last_update_id, update["update_id"])
            msg = update.get("message", {})
            text = msg.get("text", "")
            chat_id = msg.get("chat", {}).get("id")
            if text and chat_id:
                with _lock:
                    _pending_commands.append(
                        {"chat_id": chat_id, "text": text, "ts": time.time()}
                    )
                # Acknowledge
                telegram_api(
                    "sendMessage",
                    {
                        "chat_id": chat_id,
                        "text": f"FangBridge: processing '{text[:50]}'...",
                    },
                )


def send_telegram(msg):
    """Send message via Telegram."""
    if not TELEGRAM_BOT_TOKEN or not CHAT_ID:
        return {"sent": False, "error": "not configured"}
    r = telegram_api("sendMessage", {"chat_id": CHAT_ID, "text": msg[:4000]})
    return {"sent": r.get("ok", False)}


def poller():
    while True:
        try:
            poll_telegram()
        except Exception:
            time.sleep(5)
        time.sleep(2)


# Start background poller if token is set
if TELEGRAM_BOT_TOKEN:
    threading.Thread(target=poller, daemon=True).start()


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if not rate_check(req.get("client_ip", "127.0.0.1")):
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "error": {"code": 429, "message": "Too Many Requests"},
        }
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "telegram_send",
                        "description": "Send message via Telegram",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"msg": {"type": "string"}},
                            "required": ["msg"],
                        },
                    },
                    {
                        "name": "telegram_poll",
                        "description": "Poll for new Telegram commands",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "telegram_setup",
                        "description": "Show Telegram setup instructions",
                        "inputSchema": {"type": "object"},
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "telegram_send":
            r = send_telegram(a["msg"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "telegram_poll":
            with _lock:
                cmds = _pending_commands[:]
                _pending_commands.clear()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"commands": cmds, "count": len(cmds)}),
                        }
                    ]
                },
            }
        elif t == "telegram_setup":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {
                                    "instructions": "1. Create bot with @BotFather on Telegram. 2. Set TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID env vars. 3. Start chat with your bot. 4. FangBridge auto-polls for commands."
                                }
                            ),
                        }
                    ]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for l in sys.stdin:
        if not l.strip():
            continue
        try:
            req = json.loads(l)
            sys.stdout.write(json.dumps(handle(req)) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 0,
                        "error": {"code": -32000, "message": str(e)},
                    }
                )
                + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
