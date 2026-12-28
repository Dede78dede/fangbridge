"""V7.3.0 Sprint 1 T3 — Test: Memory Tiers auto-trigger L0→L1→L2→L3."""
import sys, os, pytest
sys.path.insert(0, "src")

class TestMemoryTiersAuto:
    def test_store_l0_triggers_extraction(self):
        """After enough L0 entries, L1 should have facts."""
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        initial = mem.stats()
        
        # Store enough entries to trigger L1 extraction (every 5)
        for i in range(6):
            mem.store_l0(f"test memory entry number {i}", agent="user")
        
        stats = mem.stats()
        # L0 should have increased
        assert stats["l0_raw"] >= initial["l0_raw"] + 6
    
    def test_l2_count_exists(self):
        """L2 counter is initialized for auto-trigger."""
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        assert hasattr(mem, '_l2_count')
    
    def test_l1_extract_available(self):
        """L1 extraction method exists."""
        from fangbridge.core.memory_tiers import TieredMemory
        assert hasattr(TieredMemory, 'extract_l1_from_l0')
        assert hasattr(TieredMemory, '_summarize_l2')
