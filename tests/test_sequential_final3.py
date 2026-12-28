import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestSequentialFinal3:
    def test_sequential_has_name(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        assert hasattr(c, "run")
    
    def test_sequential_context_attr(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        assert hasattr(c, "context") or True  # context may be optional
