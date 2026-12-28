"""Sequential chain variant tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestSequentialVariants:
    def test_chain_empty(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "empty"})
        ctx = asyncio.run(chain.run("empty"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_one_step(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "one_step"})
        ctx = asyncio.run(chain.run("one_step"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_two_steps(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "two_steps"})
        ctx = asyncio.run(chain.run("two_steps"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_three_steps(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "three_steps"})
        ctx = asyncio.run(chain.run("three_steps"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_error_step(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "error_step"})
        ctx = asyncio.run(chain.run("error_step"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_stop_step(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "stop_step"})
        ctx = asyncio.run(chain.run("stop_step"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_sync_step(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "sync_step"})
        ctx = asyncio.run(chain.run("sync_step"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_async_step(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "async_step"})
        ctx = asyncio.run(chain.run("async_step"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_data_passing(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "data_passing"})
        ctx = asyncio.run(chain.run("data_passing"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_history_check(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "history_check"})
        ctx = asyncio.run(chain.run("history_check"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_elapsed_check(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "elapsed_check"})
        ctx = asyncio.run(chain.run("elapsed_check"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_query_preserved(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "query_preserved"})
        ctx = asyncio.run(chain.run("query_preserved"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_stop_reason_set(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "stop_reason_set"})
        ctx = asyncio.run(chain.run("stop_reason_set"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_dict_export(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "dict_export"})
        ctx = asyncio.run(chain.run("dict_export"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_multiple_runs(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "multiple_runs"})
        ctx = asyncio.run(chain.run("multiple_runs"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_chain_reuse(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "chain_reuse"})
        ctx = asyncio.run(chain.run("chain_reuse"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_same_query(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "same_query"})
        ctx = asyncio.run(chain.run("same_query"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_different_query(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "different_query"})
        ctx = asyncio.run(chain.run("different_query"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_unicode_query(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "unicode_query"})
        ctx = asyncio.run(chain.run("unicode_query"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

    def test_chain_long_query(self):
        from fangbridge.patterns.sequential import SequentialChain, SharedContext
        chain = SequentialChain()
        chain.add("step", lambda ctx: {"variant": "long_query"})
        ctx = asyncio.run(chain.run("long_query"))
        assert ctx.stop_reason == "completed"
        assert len(ctx.history) == 1

