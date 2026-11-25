from __future__ import annotations
"""ROMA Pattern — Recursive Open Meta-Agent for FangBridge.

Implements the 4-role ROMA architecture (arXiv:2602.01848):
  1. Atomizer — decides if task is atomic or needs decomposition
  2. Planner  — recursively splits complex tasks into sub-tasks
  3. Executor — runs atomic sub-tasks (LLM, tool, API)
  4. Aggregator — merges sub-results bottom-up into final answer

All roles use existing FangBridge modules:
  Autonomy, WorkDispatcher, Gateway, SequentialChain, SharedContext
"""

import asyncio, json, time
from typing import Any, Optional

COMPLEXITY_KEYWORDS = [
    "compare", "analyze", "evaluate", "design", "build",
    "plan", "review", "audit", "migrate", "refactor",
]

class TaskNode:
    """Node in the recursive task tree."""
    def __init__(self, task: str, parent: Optional["TaskNode"] = None):
        self.task = task
        self.parent = parent
        self.children: list["TaskNode"] = []
        self.result: Optional[dict] = None  # type: ignore[type-arg]
        self.status: str = "pending"  # pending, running, done, failed
        self.depth: int = 0 if parent is None else parent.depth + 1
    
    def add_child(self, child_task: str) -> "TaskNode":
        child = TaskNode(child_task, self)
        self.children.append(child)
        return child
    
    def is_leaf(self) -> bool:
        return len(self.children) == 0
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "depth": self.depth,
            "status": self.status,
            "children": [c.to_dict() for c in self.children],
            "result": self.result,
        }


class ROMAChain:
    """ROMA recursive task decomposition and execution chain."""
    
    MAX_DEPTH = 5
    
    def __init__(self) -> None:
        self.history: list[dict] = []  # type: ignore[type-arg]
    
    def _is_atomic(self, task: str) -> bool:
        """Atomizer: decide if task can be executed directly."""
        # Already decomposed tasks are atomic
        if any(task.startswith(p) for p in ["Phase 1", "Phase 2", "Phase 3",
                "Requirements analysis", "Architecture design", "Implementation plan",
                "Research on:", "Collect data", "Analyze findings", "Generate report",
                "Compare findings"]):
            return True
        # Complexity keywords → always decompose, regardless of length
        for kw in COMPLEXITY_KEYWORDS:
            if kw in task.lower():
                return False
        # Short, non-complex tasks are atomic
        if len(task) < 20:
            return True
        return True
    
    def _decompose(self, task: str, depth: int = 0) -> TaskNode:
        """Planner: recursively split task into sub-tasks."""
        node = TaskNode(task)
        node.status = "running"
        
        if depth >= self.MAX_DEPTH or self._is_atomic(task):
            self.history.append({"role": "planner", "task": task, 
                               "decision": "atomic", "depth": depth})
            return node
        
        # Decompose into 2-4 sub-tasks
        subtasks = self._split_task(task)
        self.history.append({"role": "planner", "task": task, 
                           "decision": "decompose", "depth": depth,
                           "subtasks": subtasks})
        
        for st in subtasks:
            child = self._decompose(st, depth + 1)
            node.children.append(child)
        
        return node
    
    def _split_task(self, task: str) -> list[str]:
        """Heuristic task splitting."""
        if "compare" in task.lower() or "vs" in task.lower():
            parts = task.replace("compare ", "").replace(" vs ", "|").split("|")
            if len(parts) >= 2:
                return [
                    f"Research on: {parts[0].strip()}",
                    f"Research on: {parts[1].strip()}",
                    "Compare findings and conclude"
                ]
        
        if "design" in task.lower() or "build" in task.lower():
            return [
                f"Requirements analysis for: {task}",
                f"Architecture design for: {task}",
                f"Implementation plan for: {task}",
            ]
        
        if "review" in task.lower() or "audit" in task.lower():
            return [
                f"Collect data for: {task}",
                f"Analyze findings for: {task}",
                f"Generate report for: {task}",
            ]
        
        # Default decomposition
        return [
            f"Phase 1 - Analysis: {task}",
            f"Phase 2 - Execution: {task}",
            f"Phase 3 - Verification: {task}",
        ]
    
    async def _execute(self, node: TaskNode) -> dict[str, Any]:
        """Executor: run an atomic task via Gateway."""
        self.history.append({"role": "executor", "task": node.task})
        
        try:
            from fangbridge.core.gateway import get_gateway
            gw = get_gateway()
            result = await gw.call(node.task)
            
            if result and "error" not in result:
                node.result = {"text": result.get("text", ""), "provider": result.get("provider", "auto")}
                node.status = "done"
            else:
                node.result = {"text": f"[Executor fallback] Task noted: {node.task}", "provider": "fallback"}
                node.status = "done"
        except Exception as e:
            node.result = {"error": str(e)}
            node.status = "failed"
        
        return node.result or {}
    
    def _aggregate(self, node: TaskNode) -> str:
        """Aggregator: merge sub-results bottom-up."""
        if node.is_leaf():
            text = node.result.get("text", "") if node.result else ""
            return f"[{node.task}]: {text}"
        
        parts = []
        for child in node.children:
            parts.append(self._aggregate(child))
        
        merged = "\n\n".join(parts)
        self.history.append({"role": "aggregator", "task": node.task, 
                           "children": len(node.children), "merged_len": len(merged)})
        return f"## {node.task}\n\n{merged}"
    
    async def run(self, task: str) -> dict[str, Any]:
        """Full ROMA pipeline: Atomize → Plan → Execute → Aggregate."""
        t0 = time.time()
        
        # Step 1-2: Atomizer + Planner (build task tree)
        root = self._decompose(task)
        
        # Step 3: Executor (bottom-up: leaves first)
        async def execute_tree(node: TaskNode) -> dict[str, Any] | None:
            if node.is_leaf():
                return await self._execute(node)
            for child in node.children:
                await execute_tree(child)
            return None
        
        await execute_tree(root)
        
        # Step 4: Aggregator (bottom-up merge)
        final_text = self._aggregate(root)
        
        elapsed = time.time() - t0
        return {
            "task": task,
            "tree": root.to_dict(),
            "result": final_text,
            "history": self.history,
            "elapsed": elapsed,
            "roles_used": ["atomizer", "planner", "executor", "aggregator"],
        }


def roma_chain() -> ROMAChain:
    """Create a standard ROMA chain."""
    return ROMAChain()
