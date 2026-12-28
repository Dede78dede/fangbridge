"""FangBridge Engram Integration — Persistent cross-session memory.

Engram is an external binary that provides:
  - Persistent observation storage (survives restarts)
  - Full-text search across sessions
  - Bidirectional sync with FangBridge Memory (SQLite)
  - Timeline queries

This module wraps Engram as a first-class FangBridge component,
connected to Memory via the EngramBridge.
"""
import json
import os
import subprocess
from typing import Any, Optional

ENGRAM_BIN = "/home/linuxbrew/.linuxbrew/bin/engram"
MCP_BASE = os.path.expanduser("~/.deepseek/mcp-servers")

class Engram:
    """Persistent memory layer — survives sessions, syncs with Memory."""

    def __init__(self) -> None:
        self.available = os.path.exists(ENGRAM_BIN)

    def save(self, title: str, content: str, category: str = "observation",
             scope: str = "project") -> Optional[str]:
        """Save an observation to Engram."""
        if not self.available:
            return None
        try:
            r = subprocess.run([
                ENGRAM_BIN, "save",
                "--title", title,
                "--content", content[:5000],
                "--type", category,
                "--scope", scope
            ], capture_output=True, text=True, timeout=10)
            return r.stdout.strip() or "saved"
        except Exception as e:
            return None

    def search(self, query: str, limit: int = 5, budget_tokens: int = 800) -> list[dict[str, Any]]:
        """Search Engram for observations."""
        if not self.available:
            return []
        try:
            r = subprocess.run([
                ENGRAM_BIN, "search", query,
                "--limit", str(limit),
                "--json"
            ], capture_output=True, text=True, timeout=10)
            data = json.loads(r.stdout)
            items = data if isinstance(data, list) else data.get("results", [])
            from fangbridge.memory_storage import apply_recall_budget
            return apply_recall_budget([
                {"title": it.get("title", ""), "topic_key": it.get("topic_key", ""),
                 "content": str(it.get("content", ""))}
                for it in items[:max(1, min(limit, 50))]
            ], budget_tokens=budget_tokens, top_k=limit)
        except Exception:
            return []

    def timeline(self, limit: int = 10) -> list[dict[str, Any]]:
        """Get recent observations."""
        if not self.available:
            return []
        try:
            r = subprocess.run([
                ENGRAM_BIN, "timeline", "--limit", str(max(1, min(limit, 50)))
            ], capture_output=True, text=True, timeout=10)
            lines = r.stdout.strip().split("\n")
            return [{"content": l[:500]} for l in lines if l.strip()][:limit]
        except Exception:
            return []

    def sync_to_memory(self) -> dict[str, Any]:
        """Sync Engram observations into FangBridge Memory."""
        req = json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "engram_to_memory", "arguments": {"limit": 10}}
        })
        try:
            r = subprocess.run(
                ["python3", f"{MCP_BASE}/fangbridge_engram_bridge.py"],
                input=req + "\n", capture_output=True, text=True, timeout=20
            )
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        return json.loads(resp["result"]["content"][0]["text"])
                except Exception: pass
            return {"synced": 0}
        except Exception as e:
            return {"synced": 0, "error": str(e)}

    def sync_from_memory(self) -> dict[str, Any]:
        """Push Memory stats into Engram."""
        req = json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "engram_sync", "arguments": {}}
        })
        try:
            r = subprocess.run(
                ["python3", f"{MCP_BASE}/fangbridge_engram_bridge.py"],
                input=req + "\n", capture_output=True, text=True, timeout=20
            )
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        return json.loads(resp["result"]["content"][0]["text"])
                except Exception: pass
            return {"synced": False}
        except Exception as e:
            return {"synced": False, "error": str(e)}

_engram_instance: Optional[Engram] = None

def get_engram() -> Engram:
    global _engram_instance
    if _engram_instance is None:
        _engram_instance = Engram()
    return _engram_instance
