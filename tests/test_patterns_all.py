"""Tests for all collaboration patterns."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

_PROVIDER_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"
_PROVIDER_SKIP_REASON = "requires FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1; owner: Andrea; remedy: run only in the approved provider-integration profile"

class TestSequentialPattern:
    def test_chain_runs_all_steps(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step1", lambda ctx: {"a": 1})
        chain.add("step2", lambda ctx: {"b": 2})
        chain.add("step3", lambda ctx: {"c": 3})
        ctx = asyncio.run(chain.run("query"))
        assert len(ctx.history) == 3
        assert ctx.stop_reason == "completed"
    
    def test_chain_stops_on_error(self):
        from fangbridge.patterns.sequential import SequentialChain
        chain = SequentialChain()
        chain.add("ok", lambda ctx: {"x": 1})
        def break_it(ctx):
            ctx.stop_reason = "stop"
            return {}
        chain.add("breaker", break_it)
        chain.add("never", lambda ctx: {"should_not"})
        ctx = asyncio.run(chain.run("q"))
        assert len(ctx.history) == 2
    
    def test_shared_context_data(self):
        from fangbridge.patterns.sequential import SharedContext
        ctx = SharedContext("hello", key="val", num=42)
        assert ctx.query == "hello"
        assert ctx.data["key"] == "val"
    
    def test_shared_context_to_dict(self):
        from fangbridge.patterns.sequential import SharedContext
        ctx = SharedContext("q")
        ctx.record("agent", {"res": True})
        d = ctx.to_dict()
        assert "query" in d
        assert len(d["history"]) == 1
    
    def test_standard_chain_exists(self):
        from fangbridge.patterns.sequential import standard_chain
        chain = standard_chain()
        assert len(chain.steps) == 4
    
    def test_code_review_chain(self):
        from fangbridge.patterns.sequential import code_review_chain
        chain = code_review_chain()
        assert len(chain.steps) == 4
    
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_chain_with_real_query(self):
        from fangbridge.patterns.sequential import standard_chain
        chain = standard_chain()
        ctx = asyncio.run(chain.run("Python code question"))
        assert len(ctx.history) >= 1
        assert ctx.history[0]["agent"] == "router"

class TestWorkDispatcher:
    def test_dispatcher_processes_items(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        dp.register("echo", lambda w: {"echo": w.payload.get("msg", "")})
        dp.submit(WorkItem(id="1", task="echo", payload={"msg": "hello"}))
        results = asyncio.run(dp.process_all())
        assert results[0].result == {"echo": "hello"}
    
    def test_dispatcher_missing_handler(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        dp.submit(WorkItem(id="1", task="nonexistent"))
        results = asyncio.run(dp.process_all())
        assert "No handler" in results[0].error
    
    def test_dispatcher_retry(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        calls = []
        def flaky(w):
            calls.append(1)
            if len(calls) < 2:
                raise ValueError("transient")
            return {"ok": True}
        dp.register("flaky", flaky)
        dp.submit(WorkItem(id="1", task="flaky", max_retries=3))
        results = asyncio.run(dp.process_all())
        assert results[0].error is None
        assert len(calls) == 2
    
    def test_dispatcher_status(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        dp.register("task", lambda w: {"ok": True})
        dp.submit(WorkItem(id="1", task="task"))
        asyncio.run(dp.process_all())
        s = dp.status()
        assert s["history_size"] == 1

class TestDBPool:
    def test_db_connection(self):
        from fangbridge.core.db import get_connection, init_all_tables
        init_all_tables()
        conn = get_connection()
        assert conn is not None
    
    def test_db_tables_exist(self):
        from fangbridge.core.db import get_connection, init_all_tables
        init_all_tables()
        conn = get_connection()
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        table_names = [t[0] for t in tables]
        for expected in ["memories", "sessions", "registry", "embedding_cache"]:
            assert expected in table_names

class TestEngram:
    def test_engram_module_imports(self):
        from fangbridge.core.engram import Engram, get_engram
        e = get_engram()
        assert e is not None
    
    def test_engram_available(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        assert isinstance(e.available, bool)

class TestLogging:
    def test_logging_levels(self):
        from fangbridge.utils.logging import LEVELS, set_level, info
        set_level("ERROR")
        info("should not appear")
        set_level("INFO")
        info("should appear")
    
    def test_logging_init(self):
        from fangbridge.utils.logging import init_logger, set_uuid, get_uuid
        init_logger("test_server")
        set_uuid("test-uuid")
        assert get_uuid() == "test-uuid"
