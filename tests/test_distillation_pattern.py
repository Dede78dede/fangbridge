"""Tests for Distillation Collaboration Pattern."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

class TestDistillationChain:
    def test_init(self):
        from fangbridge.patterns.distillation import DistillationChain
        chain = DistillationChain()
        assert chain.history == []
    
    def test_run_with_fallback(self):
        from fangbridge.patterns.distillation import DistillationChain
        chain = DistillationChain()
        async def fake(query):
            return {"text": "Python is a programming language. It is widely used.", "source": "test"}
        chain._expert_answer = fake
        result = asyncio.run(chain.run("test"))
        assert result["pattern"] == "distillation"
        assert "distilled" in result
        assert len(result["distilled"]["summary"]) > 0
    
    def test_distill_empty_answer(self):
        from fangbridge.patterns.distillation import DistillationChain
        chain = DistillationChain()
        d = chain._learner_distill("", "test")
        assert d["summary"] == ""
        assert d["length_ratio"] == 0.0
    
    def test_distill_short_answer(self):
        from fangbridge.patterns.distillation import DistillationChain
        chain = DistillationChain()
        d = chain._learner_distill("Hello world. This is a test.", "test")
        assert "Hello world" in d["summary"]
    
    def test_factory(self):
        from fangbridge.patterns.distillation import distillation_chain
        chain = distillation_chain()
        assert chain is not None
        assert len(chain.history) == 0
