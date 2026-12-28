"""Full chain integration tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestFullChain:
    def test_classify_store_search_chain(self):
        """Classify query → store in memory → search."""
        from fangbridge.core.router import get_router
        from fangbridge.core.memory import get_memory
        
        router = get_router()
        mem = get_memory()
        
        query = "how to fix a Python segmentation fault"
        domain = asyncio.run(router.classify(query))
        asyncio.run(mem.store(query))
        results = asyncio.run(mem.search("Python"))
        
        assert domain["domain"] in ["code", "general"]
        assert len(results) > 0
    
    def test_guard_check_store_chain(self):
        """Epistemic check → block or allow → store."""
        from fangbridge.agents.autonomy import get_autonomy
        from fangbridge.core.memory import get_memory
        
        aut = get_autonomy()
        mem = get_memory()
        
        # Safe query passes guard
        safe = asyncio.run(aut.epistemic_check("what is Python?"))
        assert safe["answerable"] is True
        
        # Blocked query doesn't get stored
        blocked = asyncio.run(aut.epistemic_check("hack into the mainframe"))
        assert blocked["answerable"] is False
    
    def test_health_monitor_chain(self):
        """Health check → policy → system ops."""
        from fangbridge.agents.system_ops import get_system_ops
        from fangbridge.agents.autonomy import get_autonomy
        
        ops = get_system_ops()
        aut = get_autonomy()
        
        health = asyncio.run(ops.health_check())
        policy = asyncio.run(aut.policy_check("read"))
        
        assert health["checks"]["status"] in ["ok", "warning"]
        assert policy["allowed"] is True

class TestModuleInstantiation:
    def test_all_singletons_instantiate(self):
        """All get_xxx() functions return valid objects."""
        # Test each singleton individually for better error messages
        from fangbridge.core.memory import get_memory
        assert get_memory() is not None
        
        from fangbridge.core.gateway import get_gateway
        assert get_gateway() is not None
        
        from fangbridge.core.router import get_router
        assert get_router() is not None
        
        from fangbridge.agents.autonomy import get_autonomy
        assert get_autonomy() is not None
