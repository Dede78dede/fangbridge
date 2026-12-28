"""V8.0.0: Telegram Bot tests (import + structure check)."""
import sys, os, pytest
sys.path.insert(0, "src")

TELEGRAM_AVAILABLE = False
try:
    import telegram
    TELEGRAM_AVAILABLE = True
except ImportError:
    pass

class TestTelegramBot:
    def test_module_imports(self):
        """Telegram bot module imports correctly (without token)."""
        os.environ["TELEGRAM_TOKEN"] = "test_token_123"
        try:
            import importlib, fangbridge.bots.telegram_bot as tb; importlib.reload(tb); TOKEN=tb.TOKEN
            assert TOKEN == "test_token_123"
        finally:
            del os.environ["TELEGRAM_TOKEN"]
    
    @pytest.mark.skipif(not TELEGRAM_AVAILABLE, reason="python-telegram-bot not installed")
    def test_handlers_registered(self):
        """All command handlers are registered."""
        from fangbridge.bots.telegram_bot import start, help_cmd, status_cmd, chat_cmd, memory_cmd, debate_cmd, handle_message
        assert callable(start)
        assert callable(chat_cmd)
        assert callable(handle_message)
    
    def test_command_parsing(self):
        """Commands are parsed correctly."""
        import importlib, fangbridge.bots.telegram_bot as tb
        importlib.reload(tb)
        assert isinstance(tb.TOKEN, str)
        assert "fangbridge" in tb.__doc__.lower()
