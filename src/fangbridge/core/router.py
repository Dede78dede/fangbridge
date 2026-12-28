"""Adapter legacy IntentRouter sul catalogo intent unico vNext R3.

La tassonomia/scoring vive solo in fangbridge.intent_catalog
(package/wheel; shim mcp-servers per hook/meta-router repo-local).
Questo modulo conserva il contratto domain/confidence dei caller src,
senza classificatore substring parallelo.
"""
from __future__ import annotations

from typing import Any

from fangbridge import intent_catalog as _intent_catalog

DOMAINS = ["code", "system", "memory", "security", "network",
           "search", "planning", "creative", "factual", "general"]
DOMAIN_KEYWORDS: dict[str, list[str]] = {}  # legacy: nessuna tassonomia locale
_INTENT_DOMAIN = {
    "code": "code", "system": "system", "health": "system",
    "memory": "memory", "rag": "memory", "security": "security",
    "web": "search", "paper": "search", "email": "factual",
    "drive": "factual", "calendar": "planning", "tasks": "planning",
    "decide": "planning", "debate": "planning", "llm": "creative",
    "translate": "creative", "math": "factual", "phone": "network",
}


class IntentRouter:
    """Contratto legacy domain/confidence, route canonica sottostante."""

    def __init__(self) -> None:
        self.catalog = _intent_catalog
        self.learned: dict[str, str] = {}
        self.weights: dict[str, dict[str, float]] = {}

    async def classify(self, query: str) -> dict[str, Any]:
        if not query:
            return {"domain": "general", "confidence": 0.5, "intents": [],
                    "catalog_version": self.catalog.catalog_version()}
        lowered = query.lower()
        for phrase, domain in self.learned.items():
            if phrase in lowered:
                return {"domain": domain, "confidence": 0.9, "intents": [],
                        "catalog_version": self.catalog.catalog_version(),
                        "reason": "learned-overlay"}
        route = self.catalog.classify_route(query)
        domain = (_INTENT_DOMAIN.get(route["intents"][0], "general")
                  if route["intents"] else "general")
        return {"domain": domain,
                "confidence": route["confidence"] or 0.5,
                "intents": route["intents"], "routes": route["routes"],
                "ambiguous": route["ambiguous"],
                "catalog_version": route["catalog_version"],
                "reason": route["reason"]}

    async def compare(self, q1: str, q2: str) -> dict[str, Any]:
        r1 = await self.classify(q1)
        r2 = await self.classify(q2)
        return {"same_domain": r1["domain"] == r2["domain"],
                "domain1": r1["domain"], "domain2": r2["domain"]}

    async def learn(self, query: str, correct_domain: str) -> None:
        """Overlay locale esplicito; non muta il catalogo canonico."""
        if correct_domain in DOMAINS and query.strip():
            self.learned[query.strip().lower()] = correct_domain


_router: IntentRouter | None = None


def get_router() -> IntentRouter:
    global _router
    if _router is None:
        _router = IntentRouter()
    return _router
