import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestDistillation85:
    def test_distillation_init(self):
        from fangbridge.patterns.distillation import DistillationChain
        c = DistillationChain()
        assert c is not None
    
    def test_distillation_has_run(self):
        from fangbridge.patterns.distillation import DistillationChain
        c = DistillationChain()
        assert hasattr(c, "run")
