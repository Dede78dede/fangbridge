"""
FangBridge TUI Adapter — Coherent MCP wrapper for DeepSeek TUI.

Solves: schema mismatch, retries, timeouts, inconsistent param names.
Exposes 8 clean methods that never fail with raw MCP errors.

Usage from DeepSeek TUI:
    from fangbridge.tui_adapter import fang
    status = fang.status()
    results = fang.search_memory("fix integration")
    fang.save_memory("Decision: use adapter pattern", tags=["architecture"])
    fang.sync_all()
"""

import json
import os
import subprocess
from typing import Any

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
ENV = {**os.environ}
TIMEOUT = 15  # Default MCP call timeout

def _call_mcp(server: str, tool: str, args: dict[str, Any], timeout: int = TIMEOUT) -> dict[str, Any]:
    """Call an MCP server tool with retry on schema mismatch."""
    req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                      "params": {"name": tool, "arguments": args}})
    for attempt in range(2):
        try:
            r = subprocess.run(["python3", f"{BASE}/{server}"], input=req + "\n",
                             capture_output=True, text=True, timeout=timeout, env=ENV)
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        text = resp["result"]["content"][0]["text"]
                        try:
                            return {"ok": True, "data": json.loads(text)}
                        except Exception:
                            return {"ok": True, "data": text}
                    elif "error" in resp:
                        err = resp["error"].get("message", "unknown")
                        if attempt == 0 and "Missing required" in err:
                            continue  # Retry once
                        return {"ok": False, "error": err}
                except Exception:
                    pass
            return {"ok": False, "error": f"no response (stderr: {r.stderr[:80]})"}
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"timeout after {timeout}s"}
    return {"ok": False, "error": "max retries"}


class FangBridge:
    """Clean interface to FangBridge from DeepSeek TUI."""

    def status(self) -> dict[str, Any]:
        """System status: RAM, disk, memory, MCP count, OpenFang, Engram."""
        result = _call_mcp("fangbridge_dashboard.py", "stato", {})
        return result.get("data", result) if result.get("ok") else result

    def search_memory(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """Search FangBridge semantic memory."""
        result = _call_mcp("fangbridge_memory.py", "memory_search", {"query": query})
        if result.get("ok"):
            return result["data"] if isinstance(result["data"], list) else []
        # Fallback to thin search
        result2 = _call_mcp("fangbridge_memory_thin.py", "memory_search", {"query": query})
        if result2.get("ok") and isinstance(result2.get("data"), list):
            return result2["data"]
        return []

    def save_memory(self, content: str, tags: list[str] | None = None,
                    collection: str = "observation") -> dict[str, Any]:
        """Save to FangBridge memory."""
        args: dict[str, Any] = {"content": content, "collection": collection}
        if tags:
            args["tags"] = tags
        # Try full memory store (with embedding)
        result = _call_mcp("fangbridge_memory.py", "memory_store", args, timeout=20)
        if result.get("ok"):
            return result
        # Fallback: thin store
        args2: dict[str, Any] = {"content": content}
        return _call_mcp("fangbridge_memory_thin.py", "memory_store", args2)

    def search_engram(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """Search Engram persistent memory."""
        result = _call_mcp("fangbridge_engram_bridge.py", "engram_search",
                          {"query": query, "top_k": top_k})
        if result.get("ok"):
            return result["data"] if isinstance(result["data"], list) else []
        return []

    def memory_stats(self) -> dict[str, Any]:
        """Memory tier statistics."""
        result = _call_mcp("fangbridge_memory.py", "memory_stats", {})
        return result.get("data", result) if result.get("ok") else result

    def gateway_status(self) -> dict[str, Any]:
        """LLM Gateway status."""
        result = _call_mcp("llm_gateway.py", "llm_gateway_status", {})
        return result.get("data", result) if result.get("ok") else result

    def sync_all(self) -> dict[str, Any]:
        """Bidirectional sync: Engram ↔ Memory."""
        result = _call_mcp("fangbridge_engram_bridge.py", "bridge_full_sync", {}, timeout=60)
        return result.get("data", result) if result.get("ok") else result

    def openfang_status(self) -> dict[str, Any]:
        """OpenFang connectivity and tool list."""
        result = _call_mcp("fangbridge_openfang_bridge.py", "of_status", {})
        return result.get("data", result) if result.get("ok") else result

    def run_pattern(self, pattern: str, query: str) -> dict[str, Any]:
        """Run an AI pattern (sequential, roma, debate, mixture, distillation)."""
        mapping = {
            "sequential": ("fangbridge_sequential.py", "sequential_run"),
            "roma": ("fangbridge_roma.py", "roma_run"),
            "debate": ("fangbridge_debate.py", "debate_run"),
            "mixture": ("fangbridge_mixture.py", "mixture_run"),
            "distillation": ("fangbridge_distillation.py", "distill_run"),
        }
        if pattern not in mapping:
            return {"ok": False, "error": f"Unknown pattern: {pattern}"}
        server, tool = mapping[pattern]
        args = {"query": query} if pattern != "debate" else {"topic": query, "rounds": 1}
        result = _call_mcp(server, tool, args, timeout=60)
        return result.get("data", result) if result.get("ok") else result

    def validate(self) -> dict[str, Any]:
        """Validate all services and configuration."""
        results: dict[str, Any] = {}
        # Config
        try:
            from fangbridge.config import get_unified_config
            cfg = get_unified_config()
            results["config"] = cfg.validate()
        except Exception as e:
            results["config"] = {"error": str(e)[:100]}
        # Memory
        results["memory"] = bool(self.memory_stats().get("total", 0) > 0)
        # Gateway
        results["gateway"] = self.gateway_status().get("online", False) if self.gateway_status().get("ok", True) else False
        # OpenFang
        of = self.openfang_status()
        results["openfang"] = of.get("available", False) if isinstance(of, dict) else False
        # Count OK
        ok = sum(1 for v in results.values() if v is True or (isinstance(v, dict) and v.get("valid")))
        results["summary"] = f"{ok}/{len(results)} checks passed"
        return results


# Singleton
_fang: FangBridge | None = None

def get_fang() -> FangBridge:
    global _fang
    if _fang is None:
        _fang = FangBridge()
    return _fang
