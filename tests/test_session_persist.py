"""Session persistence tests."""
import sys, os, asyncio, pytest, tempfile
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.session import SessionStore

class TestSessionPersistence:
    def test_session_file_persistence(self):
        """Session persists to file DB."""
        tmp = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
        tmp.close()
        try:
            s = SessionStore(tmp.name)
            sid = asyncio.run(s.save("persisted session"))
            # Reopen
            s2 = SessionStore(tmp.name)
            results = asyncio.run(s2.list_sessions(10))
            assert len(results) > 0
        finally:
            os.unlink(tmp.name)
    
    def test_session_list_limit(self):
        """Session list respects limit."""
        s = SessionStore(":memory:")
        for i in range(10):
            asyncio.run(s.save(f"session {i}"))
        results = asyncio.run(s.list_sessions(3))
        assert len(results) <= 3
