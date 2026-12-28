import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestMixture85:
    def test_mixture_init(self):
        from fangbridge.patterns.mixture import MixtureChain
        c = MixtureChain(top_k=2)
        assert c is not None
    
    def test_mixture_has_run(self):
        from fangbridge.patterns.mixture import MixtureChain
        c = MixtureChain(top_k=3)
        assert hasattr(c, "run")
    
    def test_mixture_top_k_config(self):
        from fangbridge.patterns.mixture import MixtureChain
        c1 = MixtureChain(top_k=1)
        c5 = MixtureChain(top_k=5)
        assert c1 is not None
        assert c5 is not None
