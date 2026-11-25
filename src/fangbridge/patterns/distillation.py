from __future__ import annotations
"""Distillation Collaboration Pattern - Expert -> Learner knowledge transfer."""
import asyncio, time, re
from typing import Any

class DistillationChain:
    """Expert -> Learner knowledge distillation."""
    
    def __init__(self) -> None:
        self.history: list[dict[str, Any]] = []
    
    async def _expert_answer(self, query: str) -> dict[str, Any]:
        try:
            from fangbridge.core.gateway import LLMGateway
            gw = LLMGateway()
            result = await gw.call(query)
            if result and "error" not in result:
                return {"text": result.get("text", ""), "source": "gateway"}
        except Exception:
            pass
        return {"text": f"Expert fallback for: {query}", "source": "fallback"}
    
    def _learner_distill(self, expert_answer: str, query: str) -> dict[str, Any]:
        sentences = expert_answer.replace("\n", " ").split(".")
        summary = ". ".join(s[:200] for s in sentences[:3] if s.strip())
        keywords = list(set(re.findall(r'[A-Z][a-z]+', expert_answer)))[:5]
        return {
            "summary": summary[:300],
            "keywords": keywords,
            "length_ratio": len(summary) / max(len(expert_answer), 1),
        }
    
    async def run(self, query: str) -> dict[str, Any]:
        t0 = time.time()
        expert = await self._expert_answer(query)
        distilled = self._learner_distill(expert.get("text", ""), query)
        elapsed = time.time() - t0
        result = {
            "query": query, "expert": expert, "distilled": distilled,
            "elapsed": elapsed, "pattern": "distillation",
        }
        self.history.append(result)
        return result

def distillation_chain() -> 'DistillationChain':
    return DistillationChain()
