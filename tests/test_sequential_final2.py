import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestSequentialFinal2:
    def test_sequential_run_returns(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        r = asyncio.run(c.run("coverage test"))
        assert r is not None
    
    def test_sequential_empty_query(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        r = asyncio.run(c.run(""))
        assert r is not None
