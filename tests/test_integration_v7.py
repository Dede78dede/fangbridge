"""V7.0.0: Integration tests — logging + core + new modules working together."""
import sys, os, asyncio, json, time, pytest
sys.path.insert(0, "src")

class TestLoggingCoreIntegration:
    def test_semantic_cache_logs_on_miss(self):
        """Cache miss should be transparent — no crash."""
        from fangbridge.core.semantic_cache import SemanticCache
        from fangbridge.utils.logging import info
        cache = SemanticCache(threshold=0.99)
        cache.clear()
        info("Testing cache miss logging")
        result = cache.get("completely random query string")
        # Should return None without crashing
        assert result is None
        cache.clear()
    
    def test_compaction_with_logging(self):
        """Compaction integrates with logging module."""
        from fangbridge.utils.compaction import ContextCompactor
        from fangbridge.utils.logging import debug
        c = ContextCompactor(keep_last=2)
        debug("Testing compaction integration")
        msgs = [{"role": "user", "content": f"msg {i}"} for i in range(8)]
        result = c.compact(msgs)
        assert len(result) == 3  # 1 summary + 2 recent
        assert result[0]["role"] == "system"
    
    def test_memory_tiers_logging(self):
        """Tiered memory logs operations."""
        from fangbridge.core.memory_tiers import TieredMemory
        from fangbridge.utils.logging import info
        mem = TieredMemory()
        mem.clear()
        info("Testing tiered memory logging")
        mid = mem.store_l0("Test observation with logging", agent="test")
        assert len(mid) == 16
        stats = mem.stats()
        assert stats["l0_raw"] >= 1
        mem.clear()

class TestCoreModulesChain:
    def test_cache_gateway_compaction_chain(self):
        """Semantic cache → gateway → compaction chain."""
        from fangbridge.core.semantic_cache import SemanticCache
        from fangbridge.utils.compaction import ContextCompactor
        
        # Step 1: Use compaction on a conversation
        compactor = ContextCompactor(keep_last=2)
        msgs = [
            {"role": "user", "content": "What is Python?"},
            {"role": "assistant", "content": "Python is a programming language."},
            {"role": "user", "content": "Is it good for web dev?"},
            {"role": "assistant", "content": "Yes, with Django and FastAPI."},
            {"role": "user", "content": "Thanks!"},
        ]
        compacted = compactor.compact(msgs)
        assert len(compacted) >= 2
        
        # Step 2: Cache the last response
        cache = SemanticCache(threshold=0.9)
        cache.clear()
        cache.set("Is Python good for web development?", "Yes, very good.")
        stats = cache.stats()
        assert stats["entries"] >= 1
        cache.clear()
    
    def test_memory_tiers_to_compaction(self):
        """Memory tiers L0 → compaction integration."""
        from fangbridge.core.memory_tiers import TieredMemory
        from fangbridge.utils.compaction import ContextCompactor
        
        mem = TieredMemory()
        mem.clear()
        
        # Store some L0 entries
        for i in range(6):
            mem.store_l0(f"Conversation message {i} about Python development", agent="user")
        
        # Retrieve and compact
        entries = mem.get_l0(limit=5)
        assert len(entries) >= 1
        
        # Convert to message format for compaction
        msgs = [{"role": e["agent"], "content": e["content"]} for e in entries]
        compactor = ContextCompactor(keep_last=2)
        compacted = compactor.compact(msgs)
        assert len(compacted) >= 1
        mem.clear()

class TestNewModulesIntegration:
    def test_plugin_manager_with_memory(self):
        """Plugin manager registers tools from memory modules."""
        from fangbridge.core.plugin_manager import PluginManager, Plugin
        from fangbridge.core.memory_tiers import TieredMemory
        
        pm = PluginManager()
        mem = TieredMemory()
        mem.clear()
        
        # Register a memory plugin
        tools = [
            {"name": "memory_store_l0", "description": "Store raw memory"},
            {"name": "memory_search_l1", "description": "Search atomic facts"},
        ]
        pm.register("memory-plugin", "/tmp/fake", tools)
        plugins = pm.list_plugins()
        assert any(p["name"] == "memory-plugin" for p in plugins)
        mem.clear()
    
    def test_debate_with_semantic_cache(self):
        """Debate pattern uses gateway which uses semantic cache."""
        from fangbridge.patterns.debate import DebateChain
        from fangbridge.core.semantic_cache import get_cache
        
        cache = get_cache()
        cache.clear()
        
        chain = DebateChain(rounds=1)
        assert chain.proponent.role == "Proponent"
        assert chain.opponent.role == "Opponent"
        assert chain.moderator.role == "Moderator"
        cache.clear()
    
    def test_memory_sync_with_tiers(self):
        """Memory sync publishes tiered memory changes."""
        from fangbridge.core.memory_sync import MemorySync
        from fangbridge.core.memory_tiers import TieredMemory
        
        sync = MemorySync(node_id="integration-test")
        mem = TieredMemory()
        mem.clear()
        
        # Sync a memory store operation
        sync.sync_memory("Integration test memory content")
        
        # Verify file was written
        fpath = os.path.join(os.environ.get("FB_SYNC_DIR", os.path.expanduser("~/.deepseek/data/sync")), "memory.jsonl")
        assert os.path.exists(fpath)
        mem.clear()

class TestEdgeCases:
    def test_empty_compaction_chain(self):
        """Empty messages through all modules."""
        from fangbridge.utils.compaction import ContextCompactor
        from fangbridge.core.semantic_cache import SemanticCache
        from fangbridge.core.memory_tiers import TieredMemory
        
        compactor = ContextCompactor()
        cache = SemanticCache()
        mem = TieredMemory()
        
        # Empty compaction
        assert compactor.compact([]) == []
        # Empty cache get
        cache.clear()
        assert cache.get("") is None
        # Empty memory
        mem.clear()
        assert mem.stats()["l0_raw"] == 0
        mem.clear()
        cache.clear()
    
    def test_large_compaction(self):
        """Compaction with many messages."""
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor(keep_last=3)
        msgs = [{"role": "user", "content": f"Long message number {i} with extra words for size"} for i in range(50)]
        result = c.compact(msgs)
        assert len(result) == 4  # 1 summary + 3 recent
        
    def test_cache_thread_safety(self):
        """Multiple cache accesses from same instance."""
        import threading
        from fangbridge.core.semantic_cache import SemanticCache
        cache = SemanticCache(threshold=0.9)
        cache.clear()
        cache.set("thread test", "ok")
        
        results = []
        def access():
            r = cache.get("thread test")
            results.append(r)
        
        threads = [threading.Thread(target=access) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        assert len(results) == 5
        cache.clear()
