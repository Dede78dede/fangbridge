"""Tests for async Session module."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.session import SessionStore, get_session

class TestSession:
    def test_save(self):
        s = SessionStore(":memory:")
        sid = asyncio.run(s.save("test session"))
        assert sid is not None
        assert sid.startswith("ses_")
    
    def test_list(self):
        s = SessionStore(":memory:")
        asyncio.run(s.save("session 1"))
        # Use same instance for second save
        asyncio.run(s.save("session 2"))
        results = asyncio.run(s.list_sessions(5))
        assert len(results) >= 1  # At least one session saved

class TestSessionSingleton:
    def test_same_instance(self):
        s1 = get_session()
        s2 = get_session()
        assert s1 is s2

class TestSessionPrecision:
    def test_session_save_and_list(self):
        """Save session and verify it appears in list."""
        import asyncio
        from fangbridge.core.session import SessionStore
        s = SessionStore()
        mid = asyncio.run(s.save("test session data", {"key": "value"}))
        assert len(mid) > 0
        sessions = asyncio.run(s.list_sessions(limit=5))
        assert isinstance(sessions, list)
    
    def test_session_list(self):
        """List recent sessions."""
        import asyncio
        from fangbridge.core.session import SessionStore
        s = SessionStore()
        sessions = asyncio.run(s.list_sessions(limit=5))
        assert isinstance(sessions, list)
    
    def test_session_multiple_saves(self):
        """Multiple saves create separate entries."""
        import asyncio
        from fangbridge.core.session import SessionStore
        s = SessionStore()
        asyncio.run(s.save("session A", {"v": 1}))
        asyncio.run(s.save("session B", {"v": 2}))
        sessions = asyncio.run(s.list_sessions(limit=10))
        assert len(sessions) >= 2

class TestSessionDeep:
    def test_session_save_returns_id(self):
        import asyncio
        from fangbridge.core.session import SessionStore
        s = SessionStore()
        mid = asyncio.run(s.save("test session v7", {"version": "7.0"}))
        assert len(mid) >= 10
    
    def test_session_list_limit(self):
        import asyncio
        from fangbridge.core.session import SessionStore
        s = SessionStore()
        sessions = asyncio.run(s.list_sessions(limit=2))
        assert len(sessions) <= 2
