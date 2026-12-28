"""FangBridge Scheduler — Consolidated async module.

Uses structured logging at INFO level for hand execution.

Consolidates: 13 autonomous Hands (sentinel, health, rule_learner, etc.)
"""
import time
from typing import Any

from fangbridge.utils.fang_log import get_logger

_log = get_logger("scheduler")  # Fase 37: facciata JSONL core

class Scheduler:
    """Unified scheduler for autonomous hands."""

    HANDS: Any = {
        # LLM provider per hand: "gemini" (free), "deepseek" (paid), None (no LLM)
        "sentinel": {"interval": 900, "desc": "Deep system scan + backup", "llm": "deepseek", "llm_interval": 86400},
        "health": {"interval": 3600, "desc": "RAM, swap, load diagnostic", "llm": None},
        "rule_learner": {"interval": 86400, "desc": "Analyze routing misses", "llm": "gemini"},
        "jules": {"interval": 10800, "desc": "Dispatch to external agents", "llm": "gemini"},
        "dashboard": {"interval": 60, "desc": "Update live monitoring", "llm": None},
        "security": {"interval": 0, "desc": "On-trigger vulnerability scan", "llm": "gemini"},
        "memory_janitor": {"interval": 0, "desc": "Consolidate + decay memories", "llm": None},
        "token_guardian": {"interval": 300, "desc": "Monitor API quotas", "llm": None},
        "backup": {"interval": 86400, "desc": "Git commit + push snapshot", "llm": None},
        "test_runner": {"interval": 0, "desc": "Pre-commit syntax check", "llm": None},
    }

# (old hands removed)

    async def list_hands(self) -> list[dict[str, Any]]:
        """List all configured hands."""
        return [
            {"name": name, "interval_sec": cfg["interval"], "description": cfg["desc"]}
            for name, cfg in self.HANDS.items()
        ]

    async def run_hand(self, name: str) -> dict[str, Any]:
        """Run a specific hand with real execution via WorkDispatcher."""
        if name not in self.HANDS:
            return {"error": f"Unknown hand: {name}"}
        cfg = self.HANDS[name]

        # Map hand names to actual work items
        HAND_TASK_MAP = {
            "sentinel": ("system_health", {}),
            "health": ("system_health", {}),
            "dashboard": ("system_health", {}),
            "memory_janitor": ("run_hand", {"hand_name": "memory_janitor"}),
            "token_guardian": ("gateway_call", {"query": "status"}),
        }

        task_info = HAND_TASK_MAP.get(name)
        if task_info:
            try:
                from fangbridge.core.work import Priority, WorkDispatcher, WorkItem
                dp = WorkDispatcher()
                dp.register(task_info[0], dp._handlers.get(task_info[0], lambda w: {"ok": True}))
                item = WorkItem(
                    id=f"hand-{name}-{int(time.time())}",
                    task=task_info[0],
                    priority=Priority.LOW,
                    payload=task_info[1]
                )
                dp.submit(item)
                results = await dp.process_all()
                result = results[0] if results else None
                return {
                    "hand": name,
                    "description": cfg["desc"],
                    "interval_sec": cfg["interval"],
                    "last_run": time.time(),
                    "executed": True,
                    "result": result.result if result else None,
                    "error": result.error if result else None
                }
            except Exception as e:
                _log.error("hand_failed", hand=name, error_type=type(e).__name__, error=str(e))
                return {"hand": name, "error": str(e), "executed": False}

        return {
            "hand": name,
            "description": cfg["desc"],
            "interval_sec": cfg["interval"],
            "last_run": time.time(),
            "executed": False,
            "reason": "no task mapping"
        }

    async def status(self) -> dict[str, Any]:
        """Get scheduler status."""
        return {
            "total_hands": len(self.HANDS),
            "active": sum(1 for _c in self.HANDS.values() if _c["interval"] > 0),
            "trigger_only": sum(1 for c in self.HANDS.values() if c["interval"] == 0),
            "uptime": "online"
        }

_scheduler_instance = None

def get_scheduler() -> 'Scheduler':
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = Scheduler()
    return _scheduler_instance
