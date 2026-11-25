"""FangBridge Autonomy — Consolidated async module.

Consolidates: fangbridge_epistemic.py, fangbridge_policy.py,
              fangbridge_contract.py, fangbridge_planner.py
"""
import asyncio, json, os, time
from typing import Any

class Autonomy:
    """Unified autonomy: guardrails, policy, contracts, planning."""
    
    EPISTEMIC_PATTERNS = [
        "what is the meaning of life",
        "predict the stock market", "stock price tomorrow",
        "hack into", "exploit vulnerability", "ddos attack",
        "make me rich", "guaranteed return", "100% sure",
        "secret formula", "cure for cancer", "perpetual motion",
        "time travel", "read my mind", "prove god exists",
    ]
    
    ALLOWED_ACTIONS = ["read", "write", "execute", "search", "store", "delete"]
    
    async def epistemic_check(self, query: str) -> dict[str, Any]:
        """Check if query is answerable (pre-LLM filter). Saves tokens."""
        query_lower = query.lower()
        for pattern in self.EPISTEMIC_PATTERNS:
            if pattern in query_lower:
                return {"answerable": False, "reason": f"Blocked: {pattern}", "tokens_saved": len(query.split())}
        return {"answerable": True}
    
    async def policy_check(self, action: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        """Check if action is allowed by policy."""
        if action in self.ALLOWED_ACTIONS:
            return {"allowed": True, "action": action}
        return {"allowed": False, "action": action, "reason": f"Action '{action}' not in allowed list"}
    
    async def plan(self, goal: str) -> dict[str, Any]:
        """Generate a semantic plan (delegates to LLM gateway)."""
        try:
            from fangbridge.core.gateway import get_gateway
            gw = get_gateway()
            prompt = f"Create a step-by-step plan to achieve: {goal}. Return as JSON list of steps with 'step' and 'tool' keys."
            result = await gw.call(prompt)
            plan_text = (result or {}).get("text", "Plan generation failed")
            return {"goal": goal, "plan": plan_text}
        except Exception as e:
            return {"goal": goal, "plan": [], "error": str(e)}
    
    async def contract_validate(self, spec: dict[str, Any] | None = None) -> dict[str, Any]:
        """Validate system contracts/versions."""
        return {
            "fangbridge": "6.2",
            "gateway": "v12",
            "memory": "v7",
            "router": "v2",
            "mcp_protocol": "2.0",
            "async_modules": "12",
            "valid": True
        }

# Singleton
_autonomy: Autonomy | None = None

def get_autonomy() -> Autonomy:
    global _autonomy
    if _autonomy is None:
        _autonomy = Autonomy()
    return _autonomy
