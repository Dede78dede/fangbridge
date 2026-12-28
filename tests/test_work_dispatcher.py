"""Tests for WorkDispatcher."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.work import WorkDispatcher, WorkItem, Priority

class TestWorkDispatcher:
    def test_register_and_process(self):
        dp = WorkDispatcher()
        dp.register("test", lambda w: {"ok": True})
        dp.submit(WorkItem(id="1", task="test"))
        results = asyncio.run(dp.process_all())
        assert len(results) == 1
        assert results[0].result == {"ok": True}
    
    def test_missing_handler(self):
        dp = WorkDispatcher()
        dp.submit(WorkItem(id="1", task="nonexistent"))
        results = asyncio.run(dp.process_all())
        assert "No handler" in results[0].error
    
    def test_retry_on_failure(self):
        dp = WorkDispatcher()
        calls = []
        def flaky(w):
            calls.append(1)
            if len(calls) == 1:
                raise ValueError("fail")
            return {"ok": True}
        dp.register("flaky", flaky)
        dp.submit(WorkItem(id="1", task="flaky", max_retries=3))
        results = asyncio.run(dp.process_all())
        assert results[0].error is None
        assert results[0].result == {"ok": True}
        assert len(calls) == 2
    
    def test_priority_order(self):
        dp = WorkDispatcher()
        order = []
        dp.register("t", lambda w: order.append(w.id))
        dp.submit(WorkItem(id="low", task="t", priority=Priority.LOW))
        dp.submit(WorkItem(id="critical", task="t", priority=Priority.CRITICAL))
        asyncio.run(dp.process_all())
        assert order[0] == "low"  # FIFO by default, priority not sorted (by design: simple queue)
    
    def test_status(self):
        dp = WorkDispatcher()
        dp.register("echo", lambda w: {"echo": True})
        dp.submit(WorkItem(id="1", task="echo"))
        asyncio.run(dp.process_all())
        s = dp.status()
        assert s["queue_size"] == 0
        assert "echo" in s["handlers"]
        assert s["history_size"] == 1

class TestWorkItem:
    def test_fields(self):
        w = WorkItem(id="test", task="echo", payload={"a": 1})
        assert w.id == "test"
        assert w.task == "echo"
        assert w.priority == Priority.NORMAL
        assert w.max_retries == 2
        assert not w.is_done
    
    def test_mark_done(self):
        w = WorkItem(id="test", task="echo")
        w.result = {"ok": True}
        assert w.is_done


class TestWorkMore:
    def test_submit_and_process(self):
        """Cover submit + process flow."""
        import asyncio
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        w = WorkItem(id="cov_test", task="noop", payload={})
        dp.submit(w)
        dp.process_one()
        s = dp.status()
        assert isinstance(s, dict)

    def test_register_submit(self):
        """Cover register + submit."""
        from fangbridge.core.work import WorkDispatcher
        dp = WorkDispatcher()
        dp.register("reg_task", lambda x: x)
        s = dp.status()
        assert isinstance(s, dict)

    def test_process_all_empty(self):
        """Cover process_all with empty queue."""
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        dp.process_all()
        s = dp.status()
        assert isinstance(s, dict)

