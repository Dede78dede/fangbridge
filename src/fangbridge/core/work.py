# mypy: ignore-errors
"""FangBridge Work Dispatcher — Unified task routing and execution.

Bridges the gap between:
  - Tools: MCP JSON-RPC functions (59 servers)
  - Agents: Async modules in src/fangbridge/
  - Hands: Scheduled autonomous tasks (10 hands)
  - Engram: Persistent memory/log

All communication flows through a single dispatch queue with priority,
retry, and outcome recording.
"""
import asyncio, time, json
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Optional
from enum import Enum

class Priority(Enum):
    CRITICAL = 0
    HIGH = 1
    NORMAL = 2
    LOW = 3

@dataclass
class WorkItem:
    """A unit of work flowing through the system."""
    id: str
    task: str  # e.g. "store_memory", "classify_intent", "run_sentinel"
    priority: Priority = Priority.NORMAL
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    max_retries: int = 2
    retries: int = 0
    result: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    completed_at: Optional[float] = None
    
    @property
    def is_done(self) -> bool:
        return self.result is not None or self.error is not None
    
    @property
    def age(self) -> float:
        return time.time() - self.created_at


class WorkDispatcher:
    """Central dispatcher: receives WorkItems, routes to handlers, records outcomes."""
    
    def __init__(self) -> None:
        self._queue: deque[WorkItem] = deque()
        self._handlers: dict[str, Callable[[WorkItem], Any]] = {}
        self._history: list[WorkItem] = []
        self._max_history = 500
    
    def register(self, task: str, handler: Callable[[WorkItem], Any]) -> None:
        """Register a handler for a task type."""
        self._handlers[task] = handler
    
    def submit(self, item: WorkItem) -> None:
        """Submit work to the queue."""
        self._queue.append(item)
    
    
    def start_worker(self, interval: float = 5.0) -> None:  # type: ignore[no-untyped-def]
        """Start a background worker thread that processes the queue."""
        import threading, asyncio, time
        def _loop():
            while True:
                try:
                    asyncio.run(self.process_one())
                except Exception:
                    pass
                time.sleep(interval)
        self._worker_thread = threading.Thread(target=_loop, daemon=True)
        self._worker_thread.start()

    async def process_one(self) -> WorkItem:
        """Process the next work item."""
        if not self._queue:
            raise IndexError("Queue empty")
        
        item = self._queue.popleft()
        handler = self._handlers.get(item.task)
        
        if handler is None:
            item.error = f"No handler for task: {item.task}"
            item.completed_at = time.time()
        else:
            try:
                result = handler(item)
                if asyncio.iscoroutine(result):
                    result = await result
                item.result = result if isinstance(result, dict) else {"value": result}
                item.completed_at = time.time()
            except Exception as e:
                item.retries += 1
                if item.retries <= item.max_retries:
                    self._queue.append(item)  # Retry
                else:
                    item.error = str(e)
                    item.completed_at = time.time()
        
        self._history.append(item)
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]
        
        return item
    
    async def process_all(self) -> list[WorkItem]:
        """Process all queued items."""
        results = []
        while self._queue:
            results.append(await self.process_one())
        return results
    
    def status(self) -> dict[str, Any]:
        return {
            "queue_size": len(self._queue),
            "handlers": list(self._handlers.keys()),
            "history_size": len(self._history),
            "recent": [
                {"id": w.id, "task": w.task, "ok": w.error is None}
                for w in list(self._history)[-10:]
            ]
        }


# === Pre-built dispatcher with all handlers registered ===

def default_dispatcher() -> WorkDispatcher:
    """Create a dispatcher with all core handlers registered."""
    dp = WorkDispatcher()
    
    # Router handler
    async def handle_classify(item: WorkItem) -> dict[str, Any]:
        from fangbridge.core.router import IntentRouter
        return await IntentRouter().classify(item.payload.get("query", ""))
    
    # Memory handler
    async def handle_store_memory(item: WorkItem) -> dict[str, Any] | None:
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        result = await mem.store(item.payload.get("content", ""))
        return {"stored": str(result)}
    
    # Autonomy handler
    async def handle_epistemic(item: WorkItem) -> dict:  # type: ignore[type-arg]
        from fangbridge.agents.autonomy import Autonomy
        return await Autonomy().epistemic_check(item.payload.get("query", ""))
    
    # System ops handler
    async def handle_health(item: WorkItem) -> dict:  # type: ignore[type-arg]
        from fangbridge.agents.system_ops import SystemOps
        return await SystemOps().health_check()
    
    # Gateway handler
    async def handle_gateway_call(item: WorkItem) -> dict[str, Any] | None:
        from fangbridge.core.gateway import LLMGateway
        return await LLMGateway().call(item.payload.get("query", ""))
    
    # Scheduler hand runner
    async def handle_run_hand(item: WorkItem) -> dict:  # type: ignore[type-arg]
        from fangbridge.hands.scheduler import Scheduler
        hand_name = item.payload.get("hand_name", "sentinel")
        return await Scheduler().run_hand(hand_name)
    
    # Register all
    dp.register("classify_intent", handle_classify)
    dp.register("store_memory", handle_store_memory)
    dp.register("epistemic_check", handle_epistemic)
    dp.register("system_health", handle_health)
    dp.register("gateway_call", handle_gateway_call)
    dp.register("run_hand", handle_run_hand)
    
    return dp
