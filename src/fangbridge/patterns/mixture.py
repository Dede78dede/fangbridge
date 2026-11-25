from __future__ import annotations
"""Mixture Collaboration Pattern — Multi-expert aggregation.

Inspired by RecursiveMAS Mixture pattern (arXiv:2604.25917):
  Multiple specialized agents process the same input,
  then an aggregator ranks and combines their outputs.

FangBridge implementation:
  - Experts: Router domains (code, system, security, etc.)
  - Each expert scores the query for relevance
  - Aggregator picks top-N experts and merges results
  - Fallback: weighted voting on domain classification
"""

import asyncio, time, math
from typing import Any, Optional

class ExpertOpinion:
    """Output from a single expert agent."""
    def __init__(self, expert: str, domain: str, confidence: float, result: Any = None):
        self.expert = expert
        self.domain = domain
        self.confidence = confidence
        self.result = result
        self.error: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "expert": self.expert,
            "domain": self.domain,
            "confidence": self.confidence,
            "result": self.result,
            "error": self.error,
        }


class MixtureChain:
    """Multi-expert chain: N experts → ranking → aggregation.
    
    Each expert gets the same query, scores it for relevance,
    and optionally provides a result. The aggregator picks the
    top-K experts (by confidence) and combines their outputs.
    """
    
    def __init__(self, top_k: int = 3):
        self.top_k = top_k
        self.history: list[ExpertOpinion] = []
    
    def _experts(self) -> list[str]:
        """Return available expert domains."""
        return ["code", "system", "security", "search", "planning", "memory", "general"]
    
    def _expert_score(self, expert: str, query: str) -> float:
        """Score how relevant an expert is for a query.
        
        Uses keyword matching as a lightweight proxy for embedding similarity.
        """
        KEYWORDS = {
            "code": ["code", "bug", "fix", "refactor", "compile", "debug", "python", "rust",
                     "function", "class", "import", "syntax", "error", "test"],
            "system": ["ram", "cpu", "disk", "process", "freeze", "network", "health",
                       "memory usage", "swap", "load", "ubuntu", "linux"],
            "security": ["vulnerability", "exploit", "attack", "auth", "token", "password",
                        "encrypt", "hack", "breach", "firewall"],
            "search": ["find", "search", "grep", "locate", "where", "lookup"],
            "planning": ["plan", "goal", "schedule", "task", "sprint", "roadmap", "milestone"],
            "memory": ["remember", "recall", "memory", "store", "history", "past"],
            "general": [],  # Always scores 0.1 baseline
        }
        
        query_lower = query.lower()
        keywords = KEYWORDS.get(expert, [])
        
        if not keywords:
            return 0.1  # Baseline for general
        
        matches = sum(1 for kw in keywords if kw in query_lower)
        score = min(matches / max(len(keywords) * 0.3, 1), 1.0)
        return max(score, 0.05)  # Minimum 5% for any expert
    
    def _rank_experts(self, query: str) -> list[tuple[str, float]]:
        """Rank all experts by relevance score."""
        scored = [(expert, self._expert_score(expert, query)) for expert in self._experts()]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:self.top_k]
    
    async def _execute_expert(self, expert: str, query: str, confidence: float) -> ExpertOpinion:
        """Execute one expert (via Router + Gateway if needed)."""
        opinion = ExpertOpinion(expert, expert, confidence)
        
        try:
            from fangbridge.core.gateway import LLMGateway
            gw = LLMGateway()
            prompt = f"[Expert: {expert}] {query}"
            result = await gw.call(prompt)
            
            if result and "error" not in result:
                opinion.result = {
                    "text": result.get("text", "")[:500],
                    "provider": result.get("provider", "auto"),
                }
            else:
                opinion.result = {"text": f"[{expert}] Acknowledged query: {query[:100]}"}
                opinion.confidence *= 0.5
        except Exception as e:
            opinion.error = str(e)
            opinion.result = {"text": f"[{expert}] Fallback: {query[:100]}"}
        
        return opinion
    
    async def _aggregate(self, opinions: list[ExpertOpinion]) -> dict[str, Any]:
        """Aggregate expert opinions into a final answer.
        
        Strategy: weighted voting by confidence, best response wins.
        """
        valid = [o for o in opinions if o.error is None and o.result]
        
        if not valid:
            return {"text": "No expert produced a valid result.", "experts_consulted": len(opinions)}
        
        # Sort by confidence, pick best
        valid.sort(key=lambda o: o.confidence, reverse=True)
        best = valid[0]
        
        # Build aggregated response
        parts = []
        total_conf = sum(o.confidence for o in valid)
        
        parts.append(f"[Mixture: {len(valid)}/{len(opinions)} experts, top confidence: {best.confidence:.2f}]")
        
        for i, o in enumerate(valid[:3]):
            weight = o.confidence / total_conf if total_conf > 0 else 1 / len(valid)
            text = o.result.get("text", "")[:300] if o.result else ""
            parts.append(f"\n--- {o.expert} (weight: {weight:.2f}) ---")
            parts.append(text)
        
        return {
            "text": "\n".join(parts),
            "best_expert": best.expert,
            "expert_count": len(valid),
            "total_confidence": sum(o.confidence for o in valid),
        }
    
    async def run(self, query: str) -> dict[str, Any]:
        """Full Mixture pipeline: Rank → Execute → Aggregate."""
        t0 = time.time()
        
        # Step 1: Rank experts
        ranked = self._rank_experts(query)
        
        # Step 2: Execute top-K experts (sequential for now, parallel in V7.0)
        opinions: list[ExpertOpinion] = []
        for expert, confidence in ranked:
            opinion = await self._execute_expert(expert, query, confidence)
            opinions.append(opinion)
            self.history.append(opinion)
        
        # Step 3: Aggregate
        final = await self._aggregate(opinions)
        
        elapsed = time.time() - t0
        return {
            "query": query,
            "experts_consulted": len(opinions),
            "ranked": [(e, round(c, 3)) for e, c in ranked],
            "result": final,
            "elapsed": elapsed,
            "pattern": "mixture",
        }
    
    def stats(self) -> dict[str, Any]:
        """Get mixture statistics."""
        domains: dict[str, Any] = {}
        for o in self.history:
            d = o.domain
            domains[d] = domains.get(d, 0) + 1
        return {
            "total_opinions": len(self.history),
            "domains": domains,
            "top_expert": max(domains, key=domains.get) if domains else None,  # type: ignore[[str, arg-type]
        }


def mixture_chain(top_k: int = 3) -> MixtureChain:
    """Create a standard Mixture chain."""
    return MixtureChain(top_k=top_k)
