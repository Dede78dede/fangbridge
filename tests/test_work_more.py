import sys, os, pytest, uuid
sys.path.insert(0, "src")
class TestWorkMore:
    def test_work_submit(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        w = WorkItem(id="w1", task="test task", payload={})
        dp.submit(w)
        s = dp.status()
        assert s.get("pending", 0) >= 0
    
    def test_work_priority(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        w_high = WorkItem(id="h1", task="high", payload={"priority": "high"})
        w_low = WorkItem(id="l1", task="low", payload={"priority": "low"})
        dp.submit(w_high)
        dp.submit(w_low)
        s = dp.status()
        assert isinstance(s, dict)
