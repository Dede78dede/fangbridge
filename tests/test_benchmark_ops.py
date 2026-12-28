"""Operational benchmark tests (no pytest-benchmark required)."""
import sys, os, time, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestBenchmarks:
    def test_router_speed(self):
        from fangbridge.core.router import IntentRouter
        r = IntentRouter()
        t0 = time.time()
        for _ in range(100):
            asyncio.run(r.classify("test query"))
        elapsed = time.time() - t0
        assert elapsed < 5  # <50ms per classify
    
    def test_memory_store_speed(self):
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        t0 = time.time()
        for i in range(50):
            asyncio.run(mem.store(f"bench {i}"))
        elapsed = time.time() - t0
        assert elapsed < 30
    
    def test_db_init_speed(self):
        from fangbridge.core.db import init_all_tables
        t0 = time.time()
        init_all_tables()
        elapsed = time.time() - t0
        assert elapsed < 2
    
    def test_config_load_speed(self):
        from fangbridge.utils.config import get_config
        t0 = time.time()
        for _ in range(100):
            get_config()
        elapsed = time.time() - t0
        assert elapsed < 1  # Should be cached after first
    
    def test_module_import_speed(self):
        t0 = time.time()
        from fangbridge.core.router import get_router
        elapsed = time.time() - t0
        assert elapsed < 3
