# mypy: ignore-errors
"""FangBridge Telegram Bot — chat with FangBridge from Telegram.
Uses python-telegram-bot with polling mode (no webhook needed).
Token from TELEGRAM_TOKEN env var.

Commands:
  /start   — Welcome message
  /chat    — Send prompt to LLM Gateway
  /memory  — Search memories
  /debate  — Multi-agent debate
  /status  — Dashboard + health
  /help    — Command list
  Any text → auto-chat with LLM Gateway
"""
from __future__ import annotations
import os, sys, asyncio, json, time

SRC = os.path.expanduser("~/.deepseek/src")
sys.path.insert(0, SRC)

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TOKEN = os.environ.get("TELEGRAM_TOKEN", "")

# ── Command Handlers ──────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 *FangBridge Bot* v7.0.0\n\n"
        "I'm your AI assistant. Commands:\n"
        "/chat _prompt_ — Ask me anything\n"
        "/memory _query_ — Search memories\n"
        "/debate _topic_ — Multi-agent debate\n"
        "/status — System status\n"
        "/help — This menu\n\n"
        "Or just type a message!",
        parse_mode="Markdown"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)

async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show system status."""
    try:
        from fangbridge.cli.tui import TUIBridge
        from fangbridge.core.gateway import LLMGateway
        from fangbridge.core.semantic_cache import get_cache
        
        tui = TUIBridge()
        s = await tui.status()
        h = await tui.health()
        gw = LLMGateway()
        cache = get_cache()
        cs = cache.stats()
        
        msg = (
            f"📊 *FangBridge Status*\n"
            f"Version: `{s.get('version', '?')}`\n"
            f"MCP: {h.get('mcp_servers', '?')} servers\n"
            f"RAM Free: {h.get('ram_free_mb', '?')} MB\n"
            f"Gateway: `{gw._best_free()}`\n"
            f"Cache: {cs['entries']} entries, {cs['total_hits']} hits\n"
            f"Failures: {gw._failures}\n"
            f"Sync: file mode"
        )
    except Exception as e:
        msg = f"❌ Error: {str(e)}"
    
    await update.message.reply_text(msg, parse_mode="Markdown")

async def chat_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a prompt to LLM Gateway."""
    prompt = " ".join(context.args) if context.args else ""
    if not prompt:
        await update.message.reply_text("Usage: /chat <your question>")
        return
    
    await _send_to_llm(update, prompt)

async def memory_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Search memories."""
    query = " ".join(context.args) if context.args else ""
    try:
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        if query:
            results = mem.search_l1(query, limit=5)
        else:
            results = []
        
        stats = mem.stats()
        msg = f"🧠 *Memory*\nL0: {stats['l0_raw']} | L1: {stats['l1_atomic']} | L2: {stats['l2_scenario']} | L3: {stats['l3_profile']}\n\n"
        
        if results:
            for r in results[:5]:
                msg += f"• {r['fact'][:100]}\n"
        elif query:
            msg += f"No results for \"{query}\""
        else:
            msg += "Use /memory <query> to search"
    except Exception as e:
        msg = f"❌ Memory error: {str(e)}"
    
    await update.message.reply_text(msg, parse_mode="Markdown")

async def debate_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Run multi-agent debate."""
    topic = " ".join(context.args) if context.args else ""
    if not topic:
        await update.message.reply_text("Usage: /debate <topic>")
        return
    
    await update.message.reply_text(f"⚔️ Debating: *{topic[:100]}*...", parse_mode="Markdown")
    
    try:
        from fangbridge.patterns.debate import DebateChain
        chain = DebateChain(rounds=2)
        result = await chain.run(topic)
        
        verdict = result.get("verdict", "No verdict")[:1500]
        elapsed = result.get("elapsed_ms", 0)
        msg = f"⚔️ *Debate Result*\n\n{verdict}\n\n⏱️ {elapsed}ms"
    except Exception as e:
        msg = f"❌ Debate error: {str(e)}"
    
    await update.message.reply_text(msg, parse_mode="Markdown")

# ── Default handler (auto-chat) ──────────────
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Any text message → send to LLM Gateway."""
    text = update.message.text
    if not text or text.startswith("/"):
        return
    await _send_to_llm(update, text)

async def _send_to_llm(update: Update, prompt: str):
    """Send prompt to LLM and reply."""
    await update.message.chat.send_action("typing")
    
    try:
        from fangbridge.core.gateway import LLMGateway
        from fangbridge.core.memory_tiers import get_tiered_memory
        
        # Store in L0
        mem = get_tiered_memory()
        mem.store_l0(prompt, agent="telegram_user")
        
        # Call LLM
        gw = LLMGateway()
        result = await gw.call(prompt, provider="auto")
        
        text = result.get("text", "No response") if result else "Error"
        cached = result.get("cached", False) if result else False
        provider = result.get("provider", "auto") if result else "error"
        
        # Store response
        mem.store_l0(text, agent="assistant")
        
        # Build reply
        meta = f"⚡ {provider}" + (" (cached)" if cached else "")
        full = f"{text[:3800]}\n\n_{meta}_"
        
        await update.message.reply_text(full, parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)[:500]}")

# ── Main ──────────────────────────────────────
def main():
    if not TOKEN:
        print("❌ TELEGRAM_TOKEN not set. Export it or add to ~/.deepseek/.env")
        return
    
    app = Application.builder().token(TOKEN).build()
    
    # Register handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(CommandHandler("chat", chat_cmd))
    app.add_handler(CommandHandler("memory", memory_cmd))
    app.add_handler(CommandHandler("debate", debate_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("🤖 FangBridge Telegram Bot starting (polling)...")
    print("   Send /start to your bot on Telegram")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
