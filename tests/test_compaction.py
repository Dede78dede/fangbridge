"""P5: Context Compaction tests."""
import sys, os, pytest
sys.path.insert(0, "src")
from fangbridge.utils.compaction import ContextCompactor, get_compactor

class TestCompaction:
    def test_no_compaction_small_list(self):
        """Small message list is not compacted."""
        c = ContextCompactor(keep_last=3)
        msgs = [{"role": "user", "content": "hi"}]
        result = c.compact(msgs)
        assert len(result) == 1  # Unchanged
    
    def test_compaction_reduces_size(self):
        """Large message list is reduced in size."""
        c = ContextCompactor(keep_last=2)
        msgs = [
            {"role": "user", "content": f"Message number {i}"}
            for i in range(10)
        ]
        result = c.compact(msgs)
        # Should have 1 summary + 2 recent = 3 messages
        assert len(result) == 3
        assert result[0]["role"] == "system"
        assert "[Previous context summary]" in result[0]["content"]
    
    def test_recent_messages_preserved(self):
        """Most recent messages are kept in full."""
        c = ContextCompactor(keep_last=2)
        msgs = [
            {"role": "user", "content": "old message 1"},
            {"role": "assistant", "content": "old reply 1"},
            {"role": "user", "content": "old message 2"},
            {"role": "assistant", "content": "recent reply 1"},
            {"role": "user", "content": "recent message 2"},
        ]
        result = c.compact(msgs)
        # Last 2 messages should be preserved exactly
        assert result[-2]["content"] == "recent reply 1"
        assert result[-1]["content"] == "recent message 2"
    
    def test_heuristic_summary_fallback(self):
        """Heuristic summary works without LLM."""
        c = ContextCompactor(keep_last=1)
        msgs = [
            {"role": "user", "content": "We decided to use Python"},
            {"role": "assistant", "content": "Agreed, Python is best"},
            {"role": "user", "content": "Also found a bug in login"},
            {"role": "assistant", "content": "Fixed the login bug"},
        ]
        result = c.compact(msgs)
        assert len(result) > 0
        # Should have summary + last message
        summary = result[0]["content"]
        assert "decided" in summary.lower() or "agreed" in summary.lower() or "bug" in summary.lower()
    
    def test_stats_tracking(self):
        """Stats track compactions and tokens saved."""
        c = ContextCompactor(keep_last=1)
        msgs = [
            {"role": "user", "content": f"Message {i} with some extra words for counting tokens"}
            for i in range(8)
        ]
        c.compact(msgs)
        stats = c.stats()
        assert stats["compactions"] >= 1
        assert stats["tokens_saved"] > 0
    
    def test_singleton(self):
        """get_compactor returns same instance."""
        c1 = get_compactor()
        c2 = get_compactor()
        assert c1 is c2
    
    def test_empty_list(self):
        """Empty list returns empty."""
        c = ContextCompactor()
        result = c.compact([])
        assert result == []

    def test_compaction_with_mixed_roles(self):
        """Compaction handles mixed user/assistant messages."""
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor(keep_last=2)
        msgs = [
            {"role": "system", "content": "init"},
            {"role": "user", "content": "question 1"},
            {"role": "assistant", "content": "answer 1"},
            {"role": "user", "content": "question 2"},
            {"role": "assistant", "content": "answer 2"},
        ]
        result = c.compact(msgs)
        assert len(result) >= 2
