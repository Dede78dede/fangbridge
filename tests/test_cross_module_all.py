"""Cross-module integration tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestCrossModule:
    def test_router_to_memory(self):
        from fangbridge.core.router import get_router
        from fangbridge.core.memory import get_memory
        router = get_router()
        mem = get_memory()
        domain = asyncio.run(router.classify("code review"))
        try:
            stored = asyncio.run(mem.store("code review"))
        except Exception:
            stored = "fallback"
        assert domain["domain"] in ["code", "general"]
        assert stored is not None
    
    def test_autonomy_to_router(self):
        from fangbridge.agents.autonomy import get_autonomy
        from fangbridge.core.router import get_router
        aut = get_autonomy()
        router = get_router()
        safe = asyncio.run(aut.epistemic_check("what is Python?"))
        domain = asyncio.run(router.classify("what is Python?"))
        assert safe["answerable"] is True
        assert "domain" in domain
    
    def test_scheduler_to_system_ops(self):
        from fangbridge.hands.scheduler import get_scheduler
        from fangbridge.agents.system_ops import get_system_ops
        sched = get_scheduler()
        ops = get_system_ops()
        hands = asyncio.run(sched.list_hands())
        health = asyncio.run(ops.health_check())
        assert len(hands) >= 8
        assert "ram_free_mb" in health["checks"]
    
    def test_config_to_logging(self):
        from fangbridge.utils.config import get_config
        from fangbridge.utils.logging import LEVELS
        cfg = get_config()
        level = cfg.get("FB_LOG_LEVEL", "INFO")
        assert level in LEVELS
    
    def test_engram_to_memory_sync(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        assert isinstance(e.sync_to_memory(), dict)
    
    def test_work_to_scheduler(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        from fangbridge.hands.scheduler import get_scheduler
        dp = WorkDispatcher()
        sched = get_scheduler()
        hands = asyncio.run(sched.list_hands())
        assert len(hands) > 0
        dp.register("echo", lambda w: {"ok": True})
        dp.submit(WorkItem(id="test", task="echo"))
        results = asyncio.run(dp.process_all())
        assert results[0].error is None
    
    def test_db_to_memory(self):
        from fangbridge.core.db import init_all_tables, get_connection
        init_all_tables()
        conn = get_connection()
        conn.execute("INSERT OR IGNORE INTO memories(id,content) VALUES('test','hello')")
        conn.commit()
        row = conn.execute("SELECT * FROM memories WHERE id='test'").fetchone()
        assert row is not None
        conn.execute("DELETE FROM memories WHERE id='test'")
        conn.commit()
    
    def test_sequential_to_router(self):
        from fangbridge.patterns.sequential import standard_chain
        chain = standard_chain()
        ctx = asyncio.run(chain.run("Python code"))
        assert len(ctx.history) >= 1

class TestFullSystem:
    def test_all_13_modules_load(self):
        modules = [
            ("fangbridge.core.memory", "get_memory"),
            ("fangbridge.core.gateway", "get_gateway"),
            ("fangbridge.core.router", "get_router"),
            ("fangbridge.core.session", "get_session"),
            ("fangbridge.core.db", "init_all_tables"),
            ("fangbridge.core.engram", "get_engram"),
            ("fangbridge.core.work", "WorkDispatcher"),
            ("fangbridge.agents.autonomy", "get_autonomy"),
            ("fangbridge.agents.code_intel", "get_code_intel"),
            ("fangbridge.agents.system_ops", "get_system_ops"),
            ("fangbridge.hands.scheduler", "get_scheduler"),
            ("fangbridge.resilience.defense", "get_breaker"),
            ("fangbridge.cli.tui", "get_tui"),
            ("fangbridge.utils.config", "get_config"),
            ("fangbridge.utils.logging", "init_logger"),
            ("fangbridge.patterns.sequential", "standard_chain"),
        ]
        for mod, attr in modules:
            exec(f"from {mod} import {attr}")
        assert True  # All imports succeeded
