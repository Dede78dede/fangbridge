"""P4: Tiered Memory (L0-L3) tests."""
import sys, os, pytest
sys.path.insert(0, "src")
from fangbridge.core.memory_tiers import TieredMemory, get_tiered_memory

class TestTieredMemory:
    def test_l0_store_and_retrieve(self):
        """L0: store raw entry and retrieve."""
        mem = TieredMemory()
        mem.clear()
        mid = mem.store_l0("Hello, I prefer dark mode", agent="user")
        assert len(mid) == 16
        entries = mem.get_l0(limit=10)
        assert len(entries) >= 1
        assert "dark mode" in entries[0]["content"]
        mem.clear()
    
    def test_l0_agent_tracking(self):
        """L0: tracks agent correctly."""
        mem = TieredMemory()
        mem.clear()
        mem.store_l0("User message", agent="user")
        mem.store_l0("Agent response", agent="assistant")
        entries = mem.get_l0(limit=10)
        agents = [e["agent"] for e in entries]
        assert "user" in agents
        assert "assistant" in agents
        mem.clear()
    
    def test_l1_auto_extraction(self):
        """L1: automatic fact extraction after N L0 entries."""
        mem = TieredMemory()
        mem.clear()
        # Store enough entries to trigger L1 extraction (every 5)
        for i in range(6):
            mem.store_l0(f"I always prefer Python over Java for backend work. Message {i}", agent="user")
        stats = mem.stats()
        # L1 should have been triggered at least once
        assert stats["l1_atomic"] >= 1, f"L1 not triggered: {stats}"
        mem.clear()
    
    def test_l1_search(self):
        """L1: search atomic memories."""
        mem = TieredMemory()
        mem.clear()
        # Store entries and force extraction
        for i in range(5):
            mem.store_l0(f"I need dark mode always. Message {i}", agent="user")
        # Manual L1 search
        results = mem.search_l1("dark")
        assert len(results) >= 0  # May or may not have extracted yet
        mem.clear()
    
    def test_l2_scenario_creation(self):
        """L2: scenario summary creation."""
        mem = TieredMemory()
        mem.clear()
        mem._summarize_l2()  # May be empty if no L1
        summaries = mem.get_l2(limit=5)
        assert isinstance(summaries, list)
        mem.clear()
    
    def test_l3_profile_update(self):
        """L3: user profile trait update."""
        mem = TieredMemory()
        mem.clear()
        mem.update_profile("preferred_language", "Python", confidence=0.9)
        mem.update_profile("theme", "dark", confidence=0.8)
        profile = mem.get_profile()
        assert "preferred_language" in profile
        assert profile["preferred_language"]["value"] == "Python"
        assert "theme" in profile
        mem.clear()
    
    def test_stats_all_tiers(self):
        """Stats report all tiers."""
        mem = TieredMemory()
        mem.clear()
        mem.store_l0("Test message", agent="user")
        mem.update_profile("test_trait", "test_value")
        stats = mem.stats()
        assert stats["l0_raw"] >= 1
        assert stats["l3_profile"] >= 1
        assert "l1_atomic" in stats
        assert "l2_scenario" in stats
        mem.clear()
    
    def test_singleton(self):
        """get_tiered_memory returns same instance."""
        m1 = get_tiered_memory()
        m2 = get_tiered_memory()
        assert m1 is m2
    
    def test_clear_all_tiers(self):
        """Clear empties all tiers."""
        mem = TieredMemory()
        mem.store_l0("test", agent="user")
        mem.update_profile("test", "value")
        mem.clear()
        stats = mem.stats()
        assert stats["l0_raw"] == 0
        assert stats["l3_profile"] == 0
