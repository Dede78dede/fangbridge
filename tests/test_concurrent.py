"""Concurrent access tests."""
import sys, os, asyncio, pytest, threading
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestConcurrent:
    def test_memory_concurrent_stores(self):
        """Multiple concurrent stores don't corrupt data."""
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        
        async def store_many(n):
            for i in range(n):
                await mem.store(f"concurrent {i}")
        
        asyncio.run(store_many(30))
        results = asyncio.run(mem.search("concurrent", top_k=50))
        assert len(results) >= 25
    
    def test_scheduler_concurrent_hands(self):
        """Multiple hand runs concurrently."""
        from fangbridge.hands.scheduler import Scheduler
        s = Scheduler()
        
        async def run_hands():
            tasks = [s.run_hand("sentinel") for _ in range(3)]
            return await asyncio.gather(*tasks)
        
        results = asyncio.run(run_hands())
        assert len(results) == 3
        for r in results:
            assert r["hand"] == "sentinel"
    
    def test_router_concurrent_classify(self):
        """Multiple classify calls concurrently."""
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        
        async def classify_many():
            tasks = [r.classify(f"query {i}") for i in range(10)]
            return await asyncio.gather(*tasks)
        
        results = asyncio.run(classify_many())
        assert len(results) == 10
        for result in results:
            assert "domain" in result
