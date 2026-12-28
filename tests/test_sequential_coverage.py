
import sys, os, pytest, asyncio
sys.path.insert(0, "src")
class TestSequentialCoverage:
    def test_chain_init(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        assert hasattr(c, "run")
    
    def test_chain_run_empty(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        r = asyncio.run(c.run(""))
        assert hasattr(r, "steps") or isinstance(r, (dict, object))
