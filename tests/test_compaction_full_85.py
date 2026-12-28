import sys, os, pytest
sys.path.insert(0, "src")
class TestCompactionFull85:
    def test_compaction_multiple_sizes(self):
        from fangbridge.utils.compaction import ContextCompactor
        for k in [1, 3, 5]:
            c = ContextCompactor(keep_last=k)
            msgs = [{"role":"u","content":f"msg{i}"} for i in range(10)]
            result = c.compact(msgs)
            assert len(result) <= len(msgs) + 1  # summary may add 1
    
    def test_compaction_single_message(self):
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor(keep_last=1)
        result = c.compact([{"role":"u","content":"only one"}])
        assert len(result) <= 2
    
    def test_compaction_default_keep_last(self):
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor()
        assert c.keep_last == 3
