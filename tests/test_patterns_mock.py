import sys, os, pytest, asyncio
sys.path.insert(0, "src")
from unittest.mock import patch, AsyncMock

class TestPatternsMock:
    def test_sequential_init(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        assert c is not None
    
    def test_roma_init(self):
        from fangbridge.patterns.roma import ROMAChain
        c = ROMAChain()
        assert c is not None
    
    def test_mixture_init(self):
        from fangbridge.patterns.mixture import MixtureChain
        c = MixtureChain(top_k=2)
        assert c is not None
    
    def test_distillation_init(self):
        from fangbridge.patterns.distillation import DistillationChain
        c = DistillationChain()
        assert c is not None

    def test_sequential_structure(self):
        from fangbridge.patterns.sequential import SequentialChain
        c = SequentialChain()
        assert hasattr(c, "run")
    
    def test_roma_structure(self):
        from fangbridge.patterns.roma import ROMAChain
        c = ROMAChain()
        assert hasattr(c, "run")
    
    def test_mixture_structure(self):
        from fangbridge.patterns.mixture import MixtureChain
        c = MixtureChain(top_k=3)
        assert hasattr(c, "run")
    
    def test_distillation_structure(self):
        from fangbridge.patterns.distillation import DistillationChain
        c = DistillationChain()
        assert hasattr(c, "run")
    
    def test_debate_structure(self):
        from fangbridge.patterns.debate import DebateChain
        c = DebateChain(rounds=2)
        assert c.proponent is not None
        assert c.opponent is not None
        assert c.moderator is not None
