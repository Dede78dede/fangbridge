import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestScheduler85:
    def test_scheduler_init(self):
        from fangbridge.hands.scheduler import Scheduler
        s = Scheduler()
        assert s is not None
    
    def test_scheduler_list_hands(self):
        from fangbridge.hands.scheduler import Scheduler
        s = Scheduler()
        hands = asyncio.run(s.list_hands())
        assert isinstance(hands, (list, dict, bool))
    
    def test_scheduler_status(self):
        from fangbridge.hands.scheduler import Scheduler
        s = Scheduler()
        status = asyncio.run(s.status())
        assert isinstance(status, (dict, str, bool))
    
    def test_scheduler_run_hand(self):
        from fangbridge.hands.scheduler import Scheduler
        s = Scheduler()
        result = asyncio.run(s.run_hand("test"))
        assert isinstance(result, dict)
