"""Integration-chain tests with external services isolated behind opt-in gates."""
import asyncio
import json
import os
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
PROVIDER_PROFILE_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg-data"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg-cache"))
    for key in tuple(os.environ):
        if key.startswith("FB_"):
            monkeypatch.delenv(key)

    deepseek = tmp_path / ".deepseek"
    data_dir = deepseek / "data"
    data_dir.mkdir(parents=True)
    log_dir = deepseek / "logs"
    log_dir.mkdir()

    from fangbridge.agents import autonomy, system_ops
    from fangbridge.core import db, gateway, memory, router, semantic_cache
    from fangbridge.utils import config, embedding, logging

    isolated_pool = {}
    monkeypatch.setattr(db, "DB_PATH", str(data_dir / "fangbridge.db"))
    monkeypatch.setattr(db, "_pool", isolated_pool)
    monkeypatch.setattr(memory, "_memory_store", None)
    monkeypatch.setattr(semantic_cache, "CACHE_DB", str(data_dir / "semantic_cache.db"))
    monkeypatch.setattr(semantic_cache, "_cache", None)
    monkeypatch.setattr(config, "DOTENV_PATH", str(deepseek / ".env"))
    monkeypatch.setattr(config, "_config_cache", None)
    monkeypatch.setattr(logging, "LOG_DIR", str(log_dir))
    monkeypatch.setattr(logging, "_server", "fangbridge")
    monkeypatch.setattr(logging, "_uuid", None)
    monkeypatch.setattr(logging, "_current_level", logging.LEVELS["INFO"])
    monkeypatch.setattr(router, "_router", None)
    monkeypatch.setattr(gateway, "_gateway", None)
    monkeypatch.setattr(autonomy, "_autonomy", None)
    monkeypatch.setattr(system_ops, "_system_ops", None)
    monkeypatch.setattr(embedding, "MODEL_DIR", str(deepseek / "models"))
    monkeypatch.setattr(
        embedding, "MODEL_PATH", str(deepseek / "models" / "all-MiniLM-L6-v2.onnx")
    )
    monkeypatch.setattr(embedding, "_onnx_session", None)
    monkeypatch.setattr(embedding, "_onnx_loaded", True)

    try:
        yield
    finally:
        test_memory = memory._memory_store
        if test_memory is not None:
            test_memory.close()
        test_cache = semantic_cache._cache
        if test_cache is not None:
            test_cache.conn.close()
        for connection in isolated_pool.values():
            connection.close()


class TestIntegrationChains:
    def test_chain_classify_autonomy_gateway(self, monkeypatch):
        from fangbridge.core.router import get_router
        from fangbridge.agents.autonomy import get_autonomy
        from fangbridge.core.gateway import get_gateway

        router = get_router()
        autonomy = get_autonomy()
        gateway = get_gateway()
        domain = asyncio.run(router.classify("Python bug"))
        safe = asyncio.run(autonomy.epistemic_check("Python bug"))

        monkeypatch.setenv("GEMINI_API_KEY", "offline-test-key")

        def offline_sync_call(provider, prompt, api_key):
            assert api_key == "offline-test-key"
            return {"text": "offline chain", "provider": provider}

        monkeypatch.setattr(gateway, "_sync_call", offline_sync_call)
        result = asyncio.run(gateway.call(f"offline integration chain {os.getpid()}"))
        assert domain["domain"] in {"code", "general"}
        assert safe["answerable"] is True
        assert result == {"text": "offline chain", "provider": "gemini"}

    def test_chain_store_classify_search(self):
        from fangbridge.core.memory import get_memory
        from fangbridge.core.router import get_router

        memory = get_memory()
        router = get_router()
        asyncio.run(memory.store("integration test"))
        domain = asyncio.run(router.classify("integration test"))
        results = asyncio.run(memory.search("integration"))
        assert domain["domain"] in {"general", "code"}
        assert isinstance(results, list)

    def test_chain_health_predictive(self, monkeypatch):
        from fangbridge.agents.system_ops import get_system_ops

        async def synthetic_free_ram():
            return 2048

        async def synthetic_free_disk():
            return 10.0

        ops = get_system_ops()
        monkeypatch.setattr(ops, "_free_ram", synthetic_free_ram)
        monkeypatch.setattr(ops, "_free_disk", synthetic_free_disk)
        health = asyncio.run(ops.health_check())
        prediction = asyncio.run(ops.predictive_scan())
        assert health["checks"] == {"ram_free_mb": 2048, "status": "ok"}
        assert prediction == {
            "ram_free_mb": 2048,
            "disk_free_gb": 10.0,
            "prediction": "stable",
        }

    @pytest.mark.skipif(
        not PROVIDER_PROFILE_ENABLED,
        reason=(
            "la chain sequenziale può raggiungere un provider; owner: Andrea; "
            "rimedio: eseguire soltanto nel profilo provider separato e approvato"
        ),
    )
    def test_chain_sequential_pattern(self):
        from fangbridge.patterns.sequential import standard_chain

        chain = standard_chain()
        context = asyncio.run(chain.run("test"))
        assert context is not None
        assert context.stop_reason is not None

    def test_chain_work_dispatcher(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem

        dispatcher = WorkDispatcher()
        dispatcher.register("echo", lambda item: {"echo": item.payload.get("msg")})
        dispatcher.submit(WorkItem(id="1", task="echo", payload={"msg": "test"}))
        results = asyncio.run(dispatcher.process_all())
        assert results[0].error is None

    def test_chain_engram_to_memory(self, tmp_path, monkeypatch):
        from fangbridge.core import engram

        bridge = tmp_path / ".deepseek" / "mcp-servers" / "fangbridge_engram_bridge.py"
        monkeypatch.setattr(engram, "MCP_BASE", str(bridge.parent))
        expected_request = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "engram_to_memory", "arguments": {"limit": 10}},
            }
        ) + "\n"
        synthetic_response = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"synced": 1})}]
                },
            }
        ) + "\n"
        calls = []

        def synthetic_run(args, **kwargs):
            assert args == ["python3", str(bridge)]
            assert kwargs == {
                "input": expected_request,
                "capture_output": True,
                "text": True,
                "timeout": 20,
            }
            calls.append((args, kwargs))
            return types.SimpleNamespace(stdout=synthetic_response)

        monkeypatch.setattr(engram, "subprocess", types.SimpleNamespace(run=synthetic_run))
        result = engram.Engram().sync_to_memory()
        assert calls == [(
            ["python3", str(bridge)],
            {
                "input": expected_request,
                "capture_output": True,
                "text": True,
                "timeout": 20,
            },
        )]
        assert result == {"synced": 1}

    def test_chain_db_all_modules(self):
        from fangbridge.core.db import init_all_tables, get_connection

        init_all_tables()
        connection = get_connection()
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        assert len(tables) >= 5

    def test_chain_config_logging(self):
        from fangbridge.utils.config import get_config
        from fangbridge.utils.logging import LEVELS

        config = get_config()
        level = config.get("FB_LOG_LEVEL", "INFO")
        assert level in LEVELS
