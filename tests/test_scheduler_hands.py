"""Scheduler + Hands integration tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.hands.scheduler import Scheduler

class TestSchedulerHands:
    def test_all_hands_have_description(self):
        s = Scheduler()
        hands = asyncio.run(s.list_hands())
        for hand in hands:
            assert "description" in hand
            assert len(hand["description"]) > 0
    
    def test_interval_hands_run(self):
        s = Scheduler()
        hands = asyncio.run(s.list_hands())
        for hand in hands:
            if hand["interval_sec"] > 0:
                result = asyncio.run(s.run_hand(hand["name"]))
                assert "executed" in result
    
    def test_trigger_hands_identified(self):
        s = Scheduler()
        status = asyncio.run(s.status())
        assert status["trigger_only"] > 0  # Some hands are trigger-only
