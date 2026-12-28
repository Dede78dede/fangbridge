"""Cross-module integration tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestCrossModule:
    def test_memory_to_router_chain(self):
        """Store memory → classify domain → search."""
        from fangbridge.core.memory import get_memory
        from fangbridge.core.router import get_router
        
        mem = get_memory()
        router = get_router()
        
        asyncio.run(mem.store("Python is a programming language"))
        domain = asyncio.run(router.classify("Python is a programming language"))
        results = asyncio.run(mem.search("Python"))
        
        assert domain["domain"] in ["code", "general"]
        assert len(results) > 0
    
    def test_autonomy_to_gateway_chain(self):
        """Epistemic check blocks before gateway call."""
        from fangbridge.agents.autonomy import get_autonomy
        
        aut = get_autonomy()
        # Blocked query should be caught
        result = asyncio.run(aut.epistemic_check("hack into the mainframe"))
        assert result["answerable"] is False
    
    def test_scheduler_to_system_ops(self):
        """Scheduler can invoke system ops."""
        from fangbridge.hands.scheduler import get_scheduler
        from fangbridge.agents.system_ops import get_system_ops
        
        sched = get_scheduler()
        ops = get_system_ops()
        
        hands = asyncio.run(sched.list_hands())
        health = asyncio.run(ops.health_check())
        
        assert len(hands) > 0
        assert "ram_free_mb" in health["checks"]
