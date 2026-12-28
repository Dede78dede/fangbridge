"""Tests for Scheduler module."""
import sys, os, asyncio, pytest
sys.path.insert(0, "src")
from fangbridge.hands.scheduler import Scheduler, get_scheduler

class TestScheduler:
    def test_list_hands(self):
        s = Scheduler()
        hands = asyncio.run(s.list_hands())
        assert len(hands) >= 8
    
    def test_run_hand(self):
        s = Scheduler()
        result = asyncio.run(s.run_hand("sentinel"))
        assert result["hand"] == "sentinel"
        assert result["executed"] == True
    
    def test_run_unknown_hand(self):
        s = Scheduler()
        result = asyncio.run(s.run_hand("nonexistent"))
        assert "error" in result
    
    def test_status(self):
        s = Scheduler()
        status = asyncio.run(s.status())
        assert status["total_hands"] >= 8
        assert "active" in status

class TestSchedulerSingleton:
    def test_same_instance(self):
        s1 = get_scheduler()
        s2 = get_scheduler()
        assert s1 is s2
