import sys, os, pytest
sys.path.insert(0, "src")
class TestCompaction85:
    def test_compaction_init(self):
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor()
        assert c is not None
    
    def test_compaction_keep_last(self):
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor(keep_last=2)
        msgs = [{"role":"u","content":"a"},{"role":"u","content":"b"},{"role":"u","content":"c"},{"role":"u","content":"d"},{"role":"u","content":"e"}]
        result = c.compact(msgs)
        assert len(result) <= 4  # keep_last=2 means keep 2 + summary
    
    def test_compaction_empty(self):
        from fangbridge.utils.compaction import ContextCompactor
        c = ContextCompactor()
        result = c.compact([])
        assert isinstance(result, list)
