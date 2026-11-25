"""FangBridge Intent Router — Async domain classification.

Consolidates: fangbridge_semantic_router.py (classify, compare, learn)
"""
import asyncio, json, os, time
from typing import Any

DOMAINS = ["code", "system", "memory", "security", "network",
           "search", "planning", "creative", "factual", "general"]

DOMAIN_KEYWORDS = {
    "code": ["code", "bug", "fix", "refactor", "compile", "debug", "python", "rust"],
    "system": ["ram", "cpu", "disk", "process", "freeze", "network", "health"],
    "memory": ["remember", "recall", "memory", "store", "search", "history"],
    "security": ["vulnerability", "exploit", "attack", "auth", "token"],
    "network": ["http", "api", "request", "endpoint", "socket", "proxy"],
    "search": ["find", "search", "grep", "locate", "where"],
    "planning": ["plan", "goal", "schedule", "task", "sprint"],
    "creative": ["write", "generate", "create", "design", "story"],
    "factual": ["what", "when", "who", "define", "explain"],
    "general": [],
}

class IntentRouter:
    """Keyword-based intent classification with adaptive weights."""
    
    def __init__(self) -> None:
        self.weights = self._load_weights()
    
    def _load_weights(self) -> dict[str, dict[str, float]]:
        """Load keyword weights from seed data."""
        weights = {}
        for domain, keywords in DOMAIN_KEYWORDS.items():
            weights[domain] = {kw: 1.0 for kw in keywords}
        return weights
    
    async def classify(self, query: str) -> dict[str, Any]:
        if query is None:
            return {"domain": "general", "confidence": 0.5}
        """Classify a query into a domain."""
        query_lower = query.lower()
        scores = {}
        for domain, kw_weights in self.weights.items():
            score = 0.0
            for kw, weight in kw_weights.items():
                if kw in query_lower:
                    score += weight
            if score > 0:
                scores[domain] = score
        
        if not scores:
            return {"domain": "general", "confidence": 0.5}
        
        best: str = max(scores.keys(), key=lambda k: float(scores.get(k, 0.0)))
        total = sum(scores.values())
        return {"domain": best, "confidence": scores[best] / total if total > 0 else 0.5}
    
    async def compare(self, q1: str, q2: str) -> dict[str, Any]:
        """Compare two queries for domain similarity."""
        r1 = await self.classify(q1)
        r2 = await self.classify(q2)
        same = r1["domain"] == r2["domain"]
        return {"same_domain": same, "domain1": r1["domain"], "domain2": r2["domain"]}
    
    async def learn(self, query: str, correct_domain: str) -> None:
        """Learn from a routing miss."""
        if correct_domain in DOMAINS:
            for word in query.lower().split():
                if len(word) > 2:
                    self.weights.setdefault(correct_domain, {})[word] =                         self.weights[correct_domain].get(word, 0.0) + 0.1

# Singleton
_router: IntentRouter | None = None

def get_router() -> IntentRouter:
    global _router
    if _router is None:
        _router = IntentRouter()  # type: ignore[abstract]
    return _router
