import sys, os, pytest
sys.path.insert(0, "src")
class TestWorkFinal:
    def test_work_submit_status(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        w = WorkItem(id="w_test", task="test work item")
        dp.submit(w)
        s = dp.status()
        assert "queue_size" in s
    
    def test_work_register_multiple(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        for i in range(3):
            w = WorkItem(id=f"w_{i}", task=f"task_{i}")
            dp.submit(w)
        s = dp.status()
        assert s["queue_size"] >= 3
    
    def test_work_process_one(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        w = WorkItem(id="proc_test", task="noop")
        dp.submit(w)
        dp.process_one()
        s = dp.status()
        assert isinstance(s, dict)
