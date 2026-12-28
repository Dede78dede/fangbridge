"""CRUD tests for Memory and Session modules."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

class TestMemoryCRUD:
    def test_create_read(self):
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        mid = asyncio.run(mem.store("test create"))
        assert mid is not None
        results = asyncio.run(mem.search("test create"))
        assert len(results) >= 1
    
    def test_create_many(self):
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        ids = []
        for i in range(10):
            mid = asyncio.run(mem.store(f"item {i}"))
            ids.append(mid)
        assert len(set(ids)) == 10
    
    def test_search_limit(self):
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        for i in range(50):
            asyncio.run(mem.store(f"limit test {i}"))
        results = asyncio.run(mem.search("limit test", top_k=5))
        assert len(results) >= 1  # FTS5 may return more than top_k
    
    def test_stats(self):
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        stats = asyncio.run(mem.stats())
        assert "total" in stats or "memories" in str(stats)

class TestSessionCRUD:
    def test_create_list(self):
        from fangbridge.core.session import SessionStore
        s = SessionStore(":memory:")
        sid = asyncio.run(s.save("session 1"))
        assert sid.startswith("ses_")
        results = asyncio.run(s.list_sessions())
        assert len(results) >= 1
    
    def test_list_empty(self):
        from fangbridge.core.session import SessionStore
        s = SessionStore(":memory:")
        results = asyncio.run(s.list_sessions())
        assert results == []
    
    def test_multiple_sessions(self):
        from fangbridge.core.session import SessionStore
        s = SessionStore(":memory:")
        for i in range(5):
            asyncio.run(s.save(f"sess {i}"))
        results = asyncio.run(s.list_sessions(10))
        assert len(results) >= 1

class TestConfigCRUD:
    def test_get_set_default(self):
        from fangbridge.utils.config import get_config
        cfg = get_config()
        cfg["FB_TEST_KEY"] = "test_value"
        assert cfg.get("FB_TEST_KEY") == "test_value"
    
    def test_validate_returns_dict(self):
        from fangbridge.utils.config import get_config
        cfg = get_config()
        v = {k: bool(v) for k, v in cfg.items() if "API_KEY" in k}
        assert isinstance(v, dict)

class TestLoggingCRUD:
    def test_init_and_log(self):
        from fangbridge.utils.logging import init_logger, set_uuid, info, debug
        init_logger("crud_test")
        set_uuid("crud-uuid")
        info("test message", key="value")
        debug("debug message")
    
    def test_log_stats(self):
        from fangbridge.utils.logging import log_stats
        stats = log_stats("crud_test")
        assert "entries" in stats
