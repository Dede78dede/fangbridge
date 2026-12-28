import sys, os, pytest, asyncio
sys.path.insert(0, "src")
class TestSessionFinal:
    def test_save_retrieve_cycle(self):
        from fangbridge.core.session import SessionStore
        s = SessionStore()
        mid = asyncio.run(s.save("test cycle", {"data": "value"}))
        lst = asyncio.run(s.list_sessions(limit=10))
        assert any(e.get("id") == mid or e.get("memory_id") == mid for e in lst)
    
    def test_list_empty(self):
        from fangbridge.core.session import SessionStore
        s = SessionStore()
        lst = asyncio.run(s.list_sessions(limit=1))
        assert isinstance(lst, list)
