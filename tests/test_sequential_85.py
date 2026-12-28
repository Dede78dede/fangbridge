import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestSequential85:
    def test_sequential_run_simple(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        result = asyncio.run(c.run("test sequential coverage"))
        assert result is not None
    
    def test_sequential_context_attributes(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        assert hasattr(c, "run")
    
    def test_sequential_run_empty_query(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        result = asyncio.run(c.run(""))
        assert result is not None
