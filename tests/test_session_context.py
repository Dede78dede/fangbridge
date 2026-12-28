"""Session context deep tests."""
import sys, os, asyncio, pytest, json, time
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.session import SessionStore

class TestSessionContext:
    def test_save_with_context(self):
        s = SessionStore(":memory:")
        sid = asyncio.run(s.save("summary", {"key": "value"}))
        assert sid.startswith("ses_")
    
    def test_list_after_multiple_saves(self):
        s = SessionStore(":memory:")
        for i in range(5):
            asyncio.run(s.save(f"session {i}"))
        results = asyncio.run(s.list_sessions(10))
        assert len(results) >= 1
    
    def test_list_order_descending(self):
        s = SessionStore(":memory:")
        asyncio.run(s.save("old"))
        time.sleep(0.1)
        asyncio.run(s.save("new"))
        results = asyncio.run(s.list_sessions(2))
        assert results[0]["summary"] == "new"
