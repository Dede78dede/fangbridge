"""Integration chain tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestIntegrationChains:
    def test_chain_classify_autonomy_gateway(self):
        from fangbridge.core.router import get_router
        from fangbridge.agents.autonomy import get_autonomy
        from fangbridge.core.gateway import get_gateway
        router = get_router()
        aut = get_autonomy()
        gw = get_gateway()
        domain = asyncio.run(router.classify("Python bug"))
        safe = asyncio.run(aut.epistemic_check("Python bug"))
        result = asyncio.run(gw.call("Python bug"))
        assert domain["domain"] in ["code", "general"]
        assert safe["answerable"] is True
        assert result is not None
    
    def test_chain_store_classify_search(self):
        from fangbridge.core.memory import get_memory
        from fangbridge.core.router import get_router
        mem = get_memory()
        router = get_router()
        asyncio.run(mem.store("integration test"))
        domain = asyncio.run(router.classify("integration test"))
        results = asyncio.run(mem.search("integration"))
        assert domain["domain"] in ["general", "code"]
        assert isinstance(results, list)
    
    def test_chain_health_predictive(self):
        from fangbridge.agents.system_ops import get_system_ops
        ops = get_system_ops()
        h = asyncio.run(ops.health_check())
        p = asyncio.run(ops.predictive_scan())
        assert h["checks"]["status"] in ["ok", "warning"]
        assert "prediction" in p
    
    def test_chain_sequential_pattern(self):
        from fangbridge.patterns.sequential import standard_chain
        chain = standard_chain()
        ctx = asyncio.run(chain.run("test"))
        assert ctx is not None
        assert ctx.stop_reason is not None
    
    def test_chain_work_dispatcher(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        dp.register("echo", lambda w: {"echo": w.payload.get("msg")})
        dp.submit(WorkItem(id="1", task="echo", payload={"msg": "test"}))
        results = asyncio.run(dp.process_all())
        assert results[0].error is None
    
    def test_chain_engram_to_memory(self):
        from fangbridge.core.engram import Engram
        e = Engram()
        r = e.sync_to_memory()
        assert isinstance(r, dict)
    
    def test_chain_db_all_modules(self):
        from fangbridge.core.db import init_all_tables, get_connection
        init_all_tables()
        conn = get_connection()
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        assert len(tables) >= 5
    
    def test_chain_config_logging(self):
        from fangbridge.utils.config import get_config
        from fangbridge.utils.logging import LEVELS
        cfg = get_config()
        level = cfg.get("FB_LOG_LEVEL", "INFO")
        assert level in LEVELS
