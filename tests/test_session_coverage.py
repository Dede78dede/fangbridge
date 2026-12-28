
import sys, os, pytest, asyncio
sys.path.insert(0, "src")
class TestSessionCoverage:
    def test_session_save_many(self):
        from fangbridge.core.session import SessionStore
        s = SessionStore()
        for i in range(3):
            asyncio.run(s.save(f"session_{i}", {"i": i}))
        lst = asyncio.run(s.list_sessions(limit=5))
        assert len(lst) >= 3
    
    def test_session_get(self):
        from fangbridge.core.session import get_session
        s1 = get_session()
        s2 = get_session()
        assert s1 is s2
