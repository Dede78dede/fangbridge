"""Cross-module integration tests."""
import asyncio
import json
import os
import subprocess
import sys
import pytest
_REPOSITORY_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(_REPOSITORY_ROOT, "src"))

_PROVIDER_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"
_PROVIDER_SKIP_REASON = "requires FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1; owner: Andrea; remedy: run only in the approved provider-integration profile"

class TestCrossModule:
    def test_router_to_memory(self, tmp_path, monkeypatch):
        from fangbridge.core.router import get_router
        from fangbridge.core import memory as memory_module
        from fangbridge.core.memory import MemoryStore

        monkeypatch.setattr(memory_module, "semantic_embed", lambda _text: [0.0] * 384)
        router = get_router()
        domain = asyncio.run(router.classify("code review"))
        with MemoryStore(str(tmp_path / "cross-module-memory.sqlite")) as memory:
            stored = asyncio.run(memory.store("code review"))
            results = asyncio.run(memory.search("code review"))
            assert domain["domain"] in {"code", "general"}
            assert isinstance(stored, str) and stored
            assert any(
                item["id"] == stored and item["content"] == "code review"
                for item in results
            )
    
    def test_autonomy_to_router(self):
        from fangbridge.agents.autonomy import get_autonomy
        from fangbridge.core.router import get_router
        aut = get_autonomy()
        router = get_router()
        safe = asyncio.run(aut.epistemic_check("what is Python?"))
        domain = asyncio.run(router.classify("what is Python?"))
        assert safe["answerable"] is True
        assert "domain" in domain
    
    def test_scheduler_to_system_ops(self, monkeypatch):
        from fangbridge.hands.scheduler import get_scheduler
        from fangbridge.agents import system_ops

        async def synthetic_free_ram(_self):
            return 2048

        monkeypatch.setattr(system_ops.SystemOps, "_free_ram", synthetic_free_ram)
        sched = get_scheduler()
        ops = system_ops.get_system_ops()
        hands = asyncio.run(sched.list_hands())
        health = asyncio.run(ops.health_check())
        assert len(hands) >= 8
        assert health["checks"] == {"ram_free_mb": 2048, "status": "ok"}
    
    def test_config_to_logging(self):
        from fangbridge.utils.config import get_config
        from fangbridge.utils.logging import LEVELS
        cfg = get_config()
        level = cfg.get("FB_LOG_LEVEL", "INFO")
        assert level in LEVELS
    
    def test_engram_to_memory_sync(self, monkeypatch):
        from fangbridge.core import engram

        monkeypatch.setattr(
            engram, "MCP_BASE", os.path.join(_REPOSITORY_ROOT, "mcp-servers")
        )
        calls = []

        def offline_run(argv, **kwargs):
            calls.append((argv, kwargs))
            response = {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"synced": 0})}]
                },
            }
            return subprocess.CompletedProcess(
                argv, 0, stdout=json.dumps(response) + "\n", stderr=""
            )

        monkeypatch.setattr(engram.subprocess, "run", offline_run)
        result = engram.Engram().sync_to_memory()

        assert result == {"synced": 0}
        assert len(calls) == 1
        assert calls[0][0][1] == os.path.join(
            _REPOSITORY_ROOT, "mcp-servers", "fangbridge_engram_bridge.py"
        )
    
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
    
    def test_db_to_memory(self, tmp_path, monkeypatch):
        from fangbridge.core import db

        isolated_pool = {}
        monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "cross-module.db"))
        monkeypatch.setattr(db, "_pool", isolated_pool)
        db.init_all_tables()
        conn = db.get_connection()
        conn.execute("INSERT INTO memories(id,content) VALUES('test','hello')")
        conn.commit()
        try:
            row = conn.execute(
                "SELECT id,content FROM memories WHERE id='test'"
            ).fetchone()
            assert row is not None
            assert row["id"] == "test"
            assert row["content"] == "hello"
        finally:
            for connection in isolated_pool.values():
                connection.close()
    
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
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
