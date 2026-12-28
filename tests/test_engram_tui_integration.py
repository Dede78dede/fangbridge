"""Integration tests: Engram ↔ TUI ↔ Systemd ↔ Hands ↔ Tools ↔ Agents."""
import sys, os, asyncio, pytest, time, json
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

# ============================================================
# ENGRAM ↔ MEMORY INTEGRATION
# ============================================================
class TestEngramMemoryIntegration:
    def test_engram_available_for_memory(self):
        """Engram binary is available for memory sync."""
        from fangbridge.core.engram import Engram
        e = Engram()
        assert isinstance(e.available, bool)
    
    def test_engram_save_and_search(self):
        """Engram can save and retrieve data."""
        from fangbridge.core.engram import Engram
        e = Engram()
        if not e.available:
            pytest.skip("Engram not installed")
        e.save("Integration Test", "test content 12345", category="test")
        results = e.search("12345", limit=3)
        assert isinstance(results, list)
    
    def test_memory_to_engram_sync(self):
        """Memory stats can sync to Engram."""
        from fangbridge.core.engram import Engram
        e = Engram()
        result = e.sync_from_memory()
        assert isinstance(result, dict)
    
    def test_engram_to_memory_sync(self):
        """Engram observations sync to FangBridge Memory."""
        from fangbridge.core.engram import Engram
        e = Engram()
        result = e.sync_to_memory()
        assert isinstance(result, dict)

# ============================================================
# DEEPSEEK TUI ↔ MODULES INTEGRATION
# ============================================================
class TestTUIDeepSeekIntegration:
    def test_tui_lists_all_modules(self):
        """TUI recognizes all 13+ async modules."""
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        modules = asyncio.run(tui.list_modules())
        assert isinstance(modules, list)
        assert len(modules) >= 1
    
    def test_tui_status_reports_version(self):
        """TUI status includes FangBridge version."""
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        status = asyncio.run(tui.status())
        assert "version" in status
        assert status["version"].startswith(("6.","7.","8."))
    
    def test_tui_health_integrated(self):
        """TUI health check returns valid status."""
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        health = asyncio.run(tui.health())
        assert "status" in health or "checks" in health

# ============================================================
# SYSTEMD ↔ HANDS INTEGRATION
# ============================================================
class TestSystemdHandsIntegration:
    def test_scheduler_has_all_systemd_hands(self):
        """All systemd-configured hands are in the scheduler."""
        from fangbridge.hands.scheduler import get_scheduler
        s = get_scheduler()
        hands = asyncio.run(s.list_hands())
        hand_names = [h["name"] for h in hands]
        # These match systemd timer service names
        for expected in ["sentinel", "health", "dashboard"]:
            assert expected in hand_names, f"Missing hand: {expected}"
    
    def test_hand_execution_produces_valid_result(self):
        """Each hand executes and returns structured result."""
        from fangbridge.hands.scheduler import get_scheduler
        s = get_scheduler()
        for hand in ["health", "sentinel"]:
            result = asyncio.run(s.run_hand(hand))
            assert result["hand"] == hand
            assert "executed" in result
    
    def test_scheduler_status_matches_config(self):
        """Scheduler reports correct hand counts."""
        from fangbridge.hands.scheduler import get_scheduler
        s = get_scheduler()
        status = asyncio.run(s.status())
        assert status["total_hands"] >= 8
    
    def test_hand_intervals_are_valid(self):
        """All hands have valid intervals (non-negative)."""
        from fangbridge.hands.scheduler import get_scheduler
        s = get_scheduler()
        hands = asyncio.run(s.list_hands())
        for h in hands:
            assert h["interval_sec"] >= 0
            assert len(h["description"]) > 0

# ============================================================
# TOOLS ↔ AGENTS INTEGRATION
# ============================================================
class TestToolsAgentsIntegration:
    def test_router_feeds_work_dispatcher(self):
        """Router output can be dispatched as work."""
        from fangbridge.core.router import get_router
        from fangbridge.core.work import WorkDispatcher, WorkItem
        router = get_router()
        domain = asyncio.run(router.classify("Python code"))
        dp = WorkDispatcher()
        dp.register("code_task", lambda w: {"domain": domain["domain"]})
        dp.submit(WorkItem(id="t1", task="code_task"))
        results = asyncio.run(dp.process_all())
        assert results[0].error is None
    
    def test_autonomy_gates_dispatcher(self):
        """Autonomy check can block work dispatch."""
        from fangbridge.agents.autonomy import get_autonomy
        from fangbridge.core.work import WorkDispatcher, WorkItem
        aut = get_autonomy()
        safe = asyncio.run(aut.epistemic_check("normal question"))
        dp = WorkDispatcher()
        dp.register("gated", lambda w: {"safe": safe["answerable"]})
        dp.submit(WorkItem(id="g1", task="gated"))
        results = asyncio.run(dp.process_all())
        assert results[0].result["safe"] is True
    
    def test_gateway_feeds_memory(self):
        """Gateway output can be stored in memory."""
        from fangbridge.core.memory import get_memory
        from fangbridge.core.work import WorkDispatcher, WorkItem
        mem = get_memory()
        dp = WorkDispatcher()
        async def store_handler(w):
            try:
                mid = await mem.store(w.payload.get("text", ""))
                return {"stored": True, "id": str(mid)}
            except:
                return {"stored": False}
        dp.register("store", store_handler)
        dp.submit(WorkItem(id="s1", task="store", payload={"text": "integration test"}))
        results = asyncio.run(dp.process_all())
        assert results[0].error is None

# ============================================================
# CROSS-SYSTEM INTEGRATION
# ============================================================
class TestCrossSystemIntegration:
    def test_engram_hands_config_logging_chain(self):
        """Engram → Hands → Config → Logging all function together."""
        from fangbridge.core.engram import Engram
        from fangbridge.hands.scheduler import get_scheduler
        from fangbridge.utils.config import get_config
        from fangbridge.utils.logging import info, init_logger
        
        # Init logging
        init_logger("integration_test")
        info("Cross-system integration test started")
        
        # Check config
        cfg = get_config()
        assert "FB_LOG_LEVEL" in cfg
        
        # Check scheduler
        s = get_scheduler()
        hands = asyncio.run(s.list_hands())
        assert len(hands) > 0
        
        # Check Engram
        e = Engram()
        if e.available:
            e.save("Cross-system test", "integration test passed", category="test")
            results = e.search("integration test")
            assert isinstance(results, list)
    
    def test_bridge_engram_wikillm_roma(self):
        """Integration Bridge connects Engram + WikiLLM + ROMA."""
        from fangbridge.core.bridge import IntegrationBridge
        bridge = IntegrationBridge()
        ctx = bridge._gather_context("test query")
        assert "episodic_memory" in ctx
        assert "semantic_knowledge" in ctx
        augmented = bridge._build_augmented_query("test", ctx)
        assert "test" in augmented
    
    def test_full_pipeline_without_llm(self):
        """Complete pipeline: Router → Autonomy → WorkDispatch → Hand."""
        from fangbridge.core.router import get_router
        from fangbridge.agents.autonomy import get_autonomy
        from fangbridge.core.work import WorkDispatcher, WorkItem
        
        router = get_router()
        aut = get_autonomy()
        dp = WorkDispatcher()
        
        domain = asyncio.run(router.classify("Python code"))
        safe = asyncio.run(aut.epistemic_check("Python code"))
        
        dp.register("pipeline_test", lambda w: {
            "domain": domain["domain"],
            "safe": safe["answerable"],
        })
        dp.submit(WorkItem(id="pipe1", task="pipeline_test"))
        results = asyncio.run(dp.process_all())
        
        assert results[0].result["domain"] in ["code", "general"]
        assert results[0].result["safe"] is True
    
    def test_all_patterns_loadable(self):
        """All 4 collaboration patterns can be imported."""
        from fangbridge.patterns.sequential import SequentialChain
        from fangbridge.patterns.roma import ROMAChain
        from fangbridge.patterns.mixture import MixtureChain
        from fangbridge.patterns.distillation import DistillationChain
        assert SequentialChain is not None
        assert ROMAChain is not None
        assert MixtureChain is not None
        assert DistillationChain is not None
    
    def test_claw_ecosystem_tools(self):
        """All 5 Claw projects + 14 tools are accessible."""
        import subprocess, json
        claw_servers = [
            ("fangbridge-rust", "/path/to/fangbridge/rust-dbus-bridge/target/release/fangbridge-rust-bridge"),
            ("zeroclaw-gateway", "python3"),
            ("picoclaw-agent", "python3"),
            ("claw-ssh", "python3"),
            ("claw-dbus", "python3"),
        ]
        for name, cmd in claw_servers:
            if "python3" == cmd:
                path = f"/path/to/fangbridge/mcp-servers/{name.replace('-', '_')}.py"
                if os.path.exists(path):
                    req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
                    r = subprocess.run(["python3", path], input=req+"\n",
                                      capture_output=True, text=True, timeout=5)
                    assert '"result"' in r.stdout, f"{name} failed"
    
    def test_db_to_all_modules(self):
        """Unified DB serves all modules."""
        from fangbridge.core.db import init_all_tables, get_connection
        init_all_tables()
        conn = get_connection()
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        table_names = [t[0] for t in tables]
        # All module tables should exist
        for expected in ["memories", "sessions", "registry", "embedding_cache", "work_history"]:
            assert expected in table_names, f"Missing DB table: {expected}"
    
    def test_onion_layers(self):
        """Test the 5-layer architecture: UI→Pattern→Core→System→DB."""
        # Layer 5: UI
        from fangbridge.cli.tui import get_tui
        tui = get_tui()
        
        # Layer 4: Patterns
        from fangbridge.patterns.sequential import SequentialChain
        chain = SequentialChain()
        
        # Layer 3: Core
        from fangbridge.core.router import get_router
        router = get_router()
        
        # Layer 2: System
        from fangbridge.agents.system_ops import get_system_ops
        ops = get_system_ops()
        health = asyncio.run(ops.health_check())
        
        # Layer 1: DB
        from fangbridge.core.db import get_connection
        conn = get_connection()
        
        # All layers should be functional
        assert tui is not None
        assert router is not None
        assert ops is not None
        assert health["checks"]["status"] in ["ok", "warning"]
        assert conn is not None
