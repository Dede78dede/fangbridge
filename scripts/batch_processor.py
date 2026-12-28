#!/usr/bin/env python3
"""FangBridge Batch Processor — autonomous task processing during idle hours."""
import json
import os
import queue
import subprocess
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
BASE = os.path.expanduser("~/.deepseek/mcp-servers")

class BatchProcessor:
    """Process tasks in background with priority queues."""

    def __init__(self):
        self.p0_queue = queue.Queue()   # Real-time (0 delay)
        self.p1_queue = queue.Queue()   # Batch (5-30s delay)
        self.p2_queue = queue.Queue()   # Overnight (accumulate)
        self.results = []
        self.running = True

    def submit(self, task_type: str, task_data: dict, priority: int = 1):
        """Submit a task to the queue."""
        item = {"type": task_type, "data": task_data, "ts": time.time()}
        if priority == 0:
            self.p0_queue.put(item)
        elif priority == 1:
            self.p1_queue.put(item)
        else:
            self.p2_queue.put(item)

    def process_p0(self):
        """Process real-time tasks."""
        while self.running:
            try:
                item = self.p0_queue.get(timeout=1)
                result = self._execute(item)
                self.results.append(result)
                self._save_to_memory(item, result)
            except queue.Empty:
                break

    def process_p1(self):
        """Process batch tasks (5s intervals)."""
        while self.running:
            try:
                item = self.p1_queue.get(timeout=5)
                result = self._execute(item)
                self.results.append(result)
                self._save_to_memory(item, result)
                time.sleep(5)  # Delay between batch tasks
            except queue.Empty:
                time.sleep(30)  # Idle wait

    def process_p2(self):
        """Process overnight tasks (accumulated)."""
        # Only run overnight (00-06)
        hour = datetime.now().hour
        if hour < 6:
            while self.running:
                try:
                    item = self.p2_queue.get(timeout=1)
                    result = self._execute(item)
                    self.results.append(result)
                    self._save_to_memory(item, result)
                except queue.Empty:
                    break

    def _execute(self, item: dict) -> dict:
        """Execute a task via Ollama."""
        try:
            prompt = item["data"].get("prompt", "")
            task_type = item["type"]

            # Use Dynamic Model Router
            req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                             "params":{"name":"dynamic_model_call",
                                      "arguments":{"task_type":task_type,"prompt":prompt}}})
            r = subprocess.run(["python3", f"{BASE}/fangbridge_dynamic_model.py"],
                              input=req+"\n", capture_output=True, text=True, timeout=60)
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        inner = json.loads(resp["result"]["content"][0]["text"])
                        return {"ok": True, "result": inner}
                except Exception: pass
            return {"ok": False, "error": "no response"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _save_to_memory(self, item: dict, result: dict):
        """Save execution to FangBridge memory."""
        try:
            content = f"[batch] {item['type']}: {item['data'].get('prompt','')[:100]} → {json.dumps(result)[:200]}"
            req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                             "params":{"name":"memory_store","arguments":{"content":content}}})
            subprocess.run(["python3", f"{BASE}/fangbridge_memory.py"],
                          input=req+"\n", capture_output=True, text=True, timeout=10,
                          env={**os.environ,"GEMINI_API_KEY":os.environ.get("GEMINI_API_KEY","")})
        except Exception: pass

    def status(self) -> dict:
        return {
            "p0_pending": self.p0_queue.qsize(),
            "p1_pending": self.p1_queue.qsize(),
            "p2_pending": self.p2_queue.qsize(),
            "completed": len(self.results),
        }

# ─── Scheduled tasks for 12-hour cycle ───
SCHEDULED_TASKS = {
    0:  [("memory_extract","Extract facts from recent L0 memory entries"),
         ("log_analysis","Analyze today's logs and report anomalies")],
    2:  [("cache_warming","Pre-compute embeddings for top-100 frequent queries"),
         ("wiki_enrich","Scan recent topics and enrich WikiLLM")],
    4:  [("engram_dedup","Find and merge duplicate Engram entries"),
         ("health_trend","Predict RAM/disk/CPU trend for next 12 hours")],
    6:  [("compaction","Compact conversations older than 24 hours"),
         ("daily_digest","Summarize yesterday's activity")],
    12: [("intent_reclassify","Reclassify intent patterns for better routing")],
    18: [("plugin_update","Check plugin marketplace for updates"),
         ("memory_consolidate","Consolidate L1 facts into L2 scenarios")],
}

def run_scheduled(processor: BatchProcessor, hour: int):
    """Run tasks scheduled for this hour."""
    tasks = SCHEDULED_TASKS.get(hour % 24, [])
    for task_type, prompt in tasks:
        processor.submit(task_type, {"prompt": prompt}, priority=1)

if __name__ == "__main__":
    bp = BatchProcessor()
    print(f"Batch Processor started at {datetime.now().isoformat()}")
    print(f"Mode: {'overnight' if datetime.now().hour < 6 else 'daytime'}")

    # Run scheduled tasks for current hour
    run_scheduled(bp, datetime.now().hour)

    # Process queues
    bp.process_p0()
    bp.process_p1()
    bp.process_p2()

    print(f"Status: {bp.status()}")
