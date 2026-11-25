from __future__ import annotations
"""Sequential Collaboration Pattern — Agent chain with latent state passing.

Inspired by RecursiveMAS Sequential pattern:
  Agent 1 → Agent 2 → Agent 3 → ... → Agent N → Output

In FangBridge, each "agent" is an async module.
The chain passes a SharedContext (dict) through each module sequentially.
"""

import asyncio, time, json
from typing import Any, Callable, Optional

class SharedContext:
    """Mutable context passed through the agent chain."""
    def __init__(self, query: str, **kwargs: Any):
        self.query = query
        self.data: dict[str, Any] = dict(kwargs)
        self.history: list[dict[str, Any]] = []
        self.start_ts = time.time()
        self.stop_reason: Optional[str] = None
    
    def record(self, agent: str, result: Any) -> dict[str, Any]:
        """Record agent output in history."""
        entry = {"agent": agent, "ts": time.time(), "result": result}
        self.history.append(entry)
        return entry
    
    def elapsed(self) -> float:
        return time.time() - self.start_ts
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "data": self.data,
            "history": self.history,
            "elapsed": self.elapsed(),
            "stop_reason": self.stop_reason,
        }


class SequentialChain:
    """Execute a sequence of agents, each receiving the SharedContext.
    
    The chain stops if any agent sets ctx.stop_reason.
    """
    
    def __init__(self) -> None:
        self.steps: list[tuple[str, Callable[[SharedContext], Any]]] = []
    
    def add(self, name: str, fn: Callable[[SharedContext], Any]) -> None:
        """Add an agent to the chain. fn receives ctx, returns result."""
        self.steps.append((name, fn))
    
    async def run(self, query: str, **ctx_kwargs: Any) -> SharedContext:
        """Run the chain sequentially."""
        ctx = SharedContext(query, **ctx_kwargs)
        
        for name, fn in self.steps:
            if ctx.stop_reason:
                break
            try:
                result = fn(ctx)
                if asyncio.iscoroutine(result):
                    result = await result
                ctx.record(name, result)
            except Exception as e:
                ctx.record(name, {"error": str(e)})
                ctx.stop_reason = f"error at {name}: {e}"
                break
        
        if not ctx.stop_reason:
            ctx.stop_reason = "completed"
        
        return ctx


# === Pre-built chains ===

def standard_chain() -> 'SequentialChain':
    """Standard FangBridge chain: Router → Autonomy → Gateway → Memory."""
    from fangbridge.core.router import IntentRouter
    from fangbridge.agents.autonomy import Autonomy
    from fangbridge.core.gateway import LLMGateway

    chain = SequentialChain()
    
    async def step_router(ctx: SharedContext) -> dict[str, Any]:
        router = IntentRouter()
        return await router.classify(ctx.query)
    
    async def step_autonomy(ctx: SharedContext) -> dict[str, Any]:
        aut = Autonomy()
        safe = await aut.epistemic_check(ctx.query)
        if not safe.get("answerable", True):
            ctx.stop_reason = "blocked by epistemic check"
        return safe
    
    async def step_gateway(ctx: SharedContext) -> dict[str, Any] | None:
        gw = LLMGateway()
        return await gw.call(ctx.query)
    
    async def step_memory(ctx: SharedContext) -> dict[str, Any]:
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        result = await mem.store(ctx.query)
        return {"stored": str(result)}
    
    chain.add("router", step_router)
    chain.add("autonomy", step_autonomy)
    chain.add("gateway", step_gateway)
    chain.add("memory", step_memory)
    
    return chain


def code_review_chain() -> 'SequentialChain':
    """Code review chain: CodeIntel → Router → Autonomy → Gateway."""
    from fangbridge.agents.code_intel import CodeIntel
    
    chain = SequentialChain()
    
    async def step_code_intel(ctx: SharedContext) -> dict[str, Any]:
        ci = CodeIntel()
        filepath = ctx.data.get("filepath", "")
        if filepath:
            return await ci.review(filepath)
        return {"error": "no filepath in context"}
    
    async def step_router(ctx: SharedContext) -> dict[str, Any]:
        from fangbridge.core.router import IntentRouter
        return await IntentRouter().classify(ctx.query)
    
    async def step_autonomy(ctx: SharedContext) -> dict[str, Any]:
        from fangbridge.agents.autonomy import Autonomy
        return await Autonomy().epistemic_check(ctx.query)
    
    async def step_gateway(ctx: SharedContext) -> dict[str, Any] | None:
        from fangbridge.core.gateway import LLMGateway
        return await LLMGateway().call(ctx.query)
    
    chain.add("code_intel", step_code_intel)
    chain.add("router", step_router)
    chain.add("autonomy", step_autonomy)
    chain.add("gateway", step_gateway)
    
    return chain
