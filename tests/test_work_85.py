import sys, os, pytest
sys.path.insert(0, "src")
class TestWork85:
    def test_work_submit(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        w = WorkItem(id="w85", task="push coverage test")
        dp.submit(w)
        s = dp.status()
        assert s["queue_size"] >= 1
    
    def test_work_process_one(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        w = WorkItem(id="proc85", task="process test")
        dp.submit(w)
        dp.process_one()
        s = dp.status()
        assert isinstance(s, dict)
    
    def test_work_status_keys(self):
        from fangbridge.core.work import WorkDispatcher
        dp = WorkDispatcher()
        s = dp.status()
        for key in ['queue_size', 'handlers', 'recent']:
            assert key in s
