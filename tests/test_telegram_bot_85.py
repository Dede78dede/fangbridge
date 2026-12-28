import sys, os, pytest
sys.path.insert(0, "src")
class TestTelegramBot85:
    def test_telegram_bot_import(self):
        from fangbridge.bots.telegram_bot import main
        assert callable(main)
    
    def test_telegram_bot_handlers(self):
        from fangbridge.bots import telegram_bot
        assert hasattr(telegram_bot, 'start')
        assert hasattr(telegram_bot, 'chat_cmd')
        assert hasattr(telegram_bot, 'status_cmd')
        assert hasattr(telegram_bot, 'memory_cmd')
        assert hasattr(telegram_bot, 'debate_cmd')
        assert hasattr(telegram_bot, 'handle_message')
    
    def test_telegram_bot_token(self):
        from fangbridge.bots import telegram_bot
        assert hasattr(telegram_bot, 'TOKEN')
