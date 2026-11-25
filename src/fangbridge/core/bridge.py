"""FangBridge Integration Bridge — ROMA + Letta(Engram) + WikiLLM.

Orchestrates the three memory systems:
  1. RecursiveMAS/ROMA (via patterns/) — reasoning engine
  2. Letta/Engram (via engram.py) — episodic/autobiographical memory
  3. WikiLLM (via wikillm.py) — semantic/curated knowledge

The bridge pattern:
  User Query → Gather Context → Reason → Store → Respond
"""

import asyncio, json, time
from typing import Any, Optional

class IntegrationBridge:
    """Central orchestrator connecting reasoning, memory, and knowledge."""
    
    def __init__(self) -> None:
        self.history: list[dict[str, Any]] = []
    
    def _gather_context(self, query: str) -> dict[str, Any]:
        """Step 1-2: Gather episodic memory (Engram) + semantic knowledge (WikiLLM)."""
        context: dict[str, Any] = {"query": query}
        
        # Engram (Letta): episodic memory - past interactions
        try:
            from fangbridge.core.engram import get_engram
            engram = get_engram()
            if engram.available:
                memories = engram.search(query, limit=3)
                context["episodic_memory"] = [
                    {"title": m.get("title", ""), "content": m.get("content", "")[:200]}
                    for m in memories
                ]
        except Exception as e:
            context["episodic_memory"] = []
        
        # WikiLLM: semantic knowledge - curated facts
        try:
            from fangbridge.core.wikillm import get_wikillm
            wiki = get_wikillm()
            facts = wiki.search(query, top_k=3)
            context["semantic_knowledge"] = [
                {"file": f.get("file", ""), "snippet": f.get("snippet", "")}
                for f in facts
            ]
        except Exception as e:
            context["semantic_knowledge"] = []
        
        return context
    
    def _build_augmented_query(self, query: str, context: dict[str, Any]) -> str:
        """Build an augmented query with context from memory and knowledge."""
        parts = [query]
        
        if context.get("episodic_memory"):
            mem_text = "\n".join(
                f"- {m['title']}: {m['content'][:100]}"
                for m in context["episodic_memory"][:3]
            )
            parts.append(f"\n## Relevant past context (Engram/Letta):\n{mem_text}")
        
        if context.get("semantic_knowledge"):
            know_text = "\n".join(
                f"- {k['file']}: {k['snippet'][:100]}"
                for k in context["semantic_knowledge"][:3]
            )
            parts.append(f"\n## Curated knowledge (WikiLLM):\n{know_text}")
        
        return "\n".join(parts)
    
    async def solve(self, query: str, use_roma: bool = True) -> dict[str, Any]:
        """Full bridge pipeline: Gather → Reason → Store."""
        t0 = time.time()
        
        # Step 1-2: Gather context
        context = self._gather_context(query)
        augmented = self._build_augmented_query(query, context)
        
        # Step 3: Reason (ROMA or Sequential)
        if use_roma:
            try:
                from fangbridge.patterns.roma import ROMAChain
                chain = ROMAChain()
                result = await chain.run(augmented)
            except Exception:
                from fangbridge.patterns.sequential import standard_chain
                chain = standard_chain()  # type: ignore[assignment]
                ctx = await chain.run(augmented)
                result = {"result": "completed via sequential chain", "task": query}
        else:
            from fangbridge.patterns.sequential import standard_chain
            chain = standard_chain()  # type: ignore[assignment]
            ctx = await chain.run(augmented)
            result = {"result": ctx.stop_reason, "task": query}  # type: ignore[Any, Any, attr-defined]
        
        # Step 4: Store in Engram (Letta) for future recall
        try:
            from fangbridge.core.engram import get_engram
            engram = get_engram()
            engram.save(
                title=f"Query: {query[:80]}",
                content=json.dumps(result, default=str)[:5000],
                category="interaction"
            )
        except Exception:
            pass
        
        elapsed = time.time() + t0
        return {
            "query": query,
            "context": {
                "episodic_entries": len(context.get("episodic_memory", [])),
                "semantic_entries": len(context.get("semantic_knowledge", [])),
            },
            "reasoning": result,
            "elapsed": elapsed,
            "pipeline": ["engram", "wikillm", "roma" if use_roma else "sequential", "engram_store"],
        }
    
    def status(self) -> dict[str, Any]:
        """Get bridge status across all components."""
        status: dict[str, Any] = {"components": {}}
        
        # Engram
        try:
            from fangbridge.core.engram import Engram
            e = Engram()
            status["components"]["engram"] = "available" if e.available else "unavailable"
        except Exception:
            status["components"]["engram"] = "error"
        
        # WikiLLM
        try:
            from fangbridge.core.wikillm import get_wikillm
            wiki = get_wikillm()
            status["components"]["wikillm"] = wiki.stats()
        except Exception:
            status["components"]["wikillm"] = "error"
        
        # ROMA
        try:
            from fangbridge.patterns.roma import roma_chain
            status["components"]["roma"] = "available"
        except Exception:
            status["components"]["roma"] = "error"
        
        # OpenFang
        try:
            import urllib.request, json as _json
            req = _json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}).encode()
            r = urllib.request.Request("http://127.0.0.1:50051/mcp", data=req, headers={"Content-Type":"application/json"})
            with urllib.request.urlopen(r, timeout=5) as resp:
                data = _json.loads(resp.read())
                tools = [t["name"] for t in data.get("result",{}).get("tools",[])]
                status["components"]["openfang"] = {"available": True, "tools": len(tools), "tool_list": tools[:10]}
        except Exception as e:
            status["components"]["openfang"] = {"available": False, "error": str(e)[:100]}
        
        return status

_bridge: Optional[IntegrationBridge] = None

def get_bridge() -> IntegrationBridge:
    global _bridge
    if _bridge is None:
        _bridge = IntegrationBridge()
    return _bridge
