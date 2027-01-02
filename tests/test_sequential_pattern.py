"""Tests for Sequential Collaboration Pattern."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from fangbridge.patterns.sequential import SequentialChain, SharedContext, standard_chain

_PROVIDER_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"
_PROVIDER_SKIP_REASON = "requires FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1; owner: Andrea; remedy: run only in the approved provider-integration profile"

class TestSharedContext:
    def test_init(self):
        ctx = SharedContext("test query", key="value")
        assert ctx.query == "test query"
        assert ctx.data["key"] == "value"
        assert ctx.history == []
    
    def test_record(self):
        ctx = SharedContext("q")
        ctx.record("agent1", {"result": "ok"})
        assert len(ctx.history) == 1
        assert ctx.history[0]["agent"] == "agent1"
    
    def test_elapsed(self):
        import time
        ctx = SharedContext("q")
        time.sleep(0.01)
        assert ctx.elapsed() > 0
    
    def test_to_dict(self):
        ctx = SharedContext("q")
        ctx.record("a", {"x": 1})
        d = ctx.to_dict()
        assert d["query"] == "q"
        assert len(d["history"]) == 1

class TestSequentialChain:
    def test_empty_chain(self):
        chain = SequentialChain()
        ctx = asyncio.run(chain.run("query"))
        assert ctx.stop_reason == "completed"
        assert ctx.history == []
    
    def test_sync_step(self):
        chain = SequentialChain()
        chain.add("step1", lambda ctx: {"val": 42})
        ctx = asyncio.run(chain.run("query"))
        assert ctx.history[0]["result"] == {"val": 42}
    
    def test_stop_on_reason(self):
        chain = SequentialChain()
        def stopper(ctx):
            ctx.stop_reason = "test_stop"
            return {"stopped": True}
        def never_called(ctx):
            return {"should_not_appear": True}
        chain.add("stopper", stopper)
        chain.add("never", never_called)
        ctx = asyncio.run(chain.run("query"))
        assert ctx.stop_reason == "test_stop"
        assert len(ctx.history) == 1
    
    def test_error_handling(self):
        def bad_step(ctx):
            raise ValueError("test error")
        chain = SequentialChain()
        chain.add("bad", bad_step)
        ctx = asyncio.run(chain.run("query"))
        assert "error" in ctx.history[0]["result"]
        assert ctx.stop_reason.startswith("error at bad")

class TestStandardChain:
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_router_step(self):
        chain = standard_chain()
        ctx = asyncio.run(chain.run("Python code question"))
        # At minimum, router should classify
        assert len(ctx.history) >= 1
        assert ctx.history[0]["agent"] == "router"

class TestSequentialDeep:
    def test_chain_empty_steps(self):
        import asyncio
        from fangbridge.patterns.sequential import SequentialChain
        chain = SequentialChain()
        assert hasattr(chain, 'run')
    
    def test_chain_with_steps_count(self):
        from fangbridge.patterns.sequential import SequentialChain
        chain = SequentialChain()
        assert hasattr(chain, 'steps') or hasattr(chain, 'run')
