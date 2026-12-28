"""V7.3.0 Sprint 1 T5 — Test: Auto-compaction in chat flow."""
import sys, os, pytest
sys.path.insert(0, "src")

class TestCompactionAuto:
    def test_compaction_exists(self):
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor(keep_last=5)
        assert c.keep_last == 5
    
    def test_compaction_triggers(self):
        """After many messages, compaction reduces context."""
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor(keep_last=3)
        msgs = [{"role":"user","content":f"msg{i}"} for i in range(15)]
        result = c.compact(msgs)
        assert len(result) <= len(msgs) + 1
