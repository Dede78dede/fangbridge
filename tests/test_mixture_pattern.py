"""Tests for Mixture Collaboration Pattern."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from fangbridge.patterns.mixture import MixtureChain, ExpertOpinion

class TestExpertOpinion:
    def test_init(self):
        op = ExpertOpinion("code", "code", 0.8)
        assert op.expert == "code"
        assert op.confidence == 0.8
    
    def test_to_dict(self):
        op = ExpertOpinion("system", "system", 0.5, {"text": "ok"})
        d = op.to_dict()
        assert d["expert"] == "system"
        assert d["result"] == {"text": "ok"}
    
    def test_error_field(self):
        op = ExpertOpinion("test", "test", 0.3)
        op.error = "timeout"
        assert op.to_dict()["error"] == "timeout"

class TestMixtureChain:
    def test_experts_list(self):
        chain = MixtureChain()
        experts = chain._experts()
        assert "code" in experts
        assert "general" in experts
        assert len(experts) >= 5
    
    def test_expert_score_code(self):
        chain = MixtureChain()
        score = chain._expert_score("code", "Python bug fix")
        assert score > 0.1
    
    def test_expert_score_system(self):
        chain = MixtureChain()
        score = chain._expert_score("system", "RAM usage is high")
        assert score > 0.1
    
    def test_expert_score_security(self):
        chain = MixtureChain()
        score = chain._expert_score("security", "vulnerability found")
        assert score > 0.1
    
    def test_expert_score_irrelevant(self):
        chain = MixtureChain()
        score = chain._expert_score("code", "what is the weather?")
        assert score >= 0.05  # Minimum baseline
    
    def test_rank_experts(self):
        chain = MixtureChain(top_k=3)
        ranked = chain._rank_experts("Python code bug with memory leak")
        assert len(ranked) == 3
        assert ranked[0][1] >= ranked[1][1] >= ranked[2][1]  # Sorted
    
    def test_run_fake(self):
        chain = MixtureChain(top_k=2)
        async def fake(expert, query, conf):
            op = ExpertOpinion(expert, expert, conf)
            op.result = {"text": f"[{expert}] done"}
            return op
        chain._execute_expert = fake
        result = asyncio.run(chain.run("test"))
        assert result["pattern"] == "mixture"
        assert result["experts_consulted"] == 2
    
    def test_stats(self):
        chain = MixtureChain()
        chain.history = [
            ExpertOpinion("code", "code", 0.8),
            ExpertOpinion("code", "code", 0.9),
            ExpertOpinion("system", "system", 0.5),
        ]
        stats = chain.stats()
        assert stats["top_expert"] == "code"
    
    def test_mixture_chain_factory(self):
        from fangbridge.patterns.mixture import mixture_chain
        chain = mixture_chain(top_k=5)
        assert chain.top_k == 5
        assert isinstance(chain, MixtureChain)

class TestMixtureVsRouter:
    def test_router_and_mixture_agree_on_code(self):
        from fangbridge.core.router import get_router
        from fangbridge.patterns.mixture import MixtureChain
        router = get_router()
        chain = MixtureChain()
        domain = asyncio.run(router.classify("Python bug fix"))
        ranked = chain._rank_experts("Python bug fix")
        # Router and mixture should agree on top domain
        assert domain["domain"] == ranked[0][0] or domain["domain"] in [r[0] for r in ranked[:2]]

    def test_mixture_zero_confidence(self):
        """L132: total_conf == 0 should return uniform weights."""
        import asyncio
        from fangbridge.patterns.mixture import MixtureChain
        chain = MixtureChain(top_k=3)
        async def offline_expert(expert, query, confidence):
            return ExpertOpinion(expert, expert, 0.0, {"text": "offline"})
        chain._execute_expert = offline_expert
        result = asyncio.run(chain.run('test'))
        aggregate = result["result"]
        assert aggregate["total_confidence"] == 0
        assert aggregate["text"].count("(weight: 0.33)") == 3
