#!/usr/bin/env python3
"""FangBridge Auto-Orchestrator — coordinatore centrale per tutti i task autonomi (0 token pay)."""
import json
import os
import subprocess
import time
import urllib.request
from datetime import datetime

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
OLLAMA_URL = "http://localhost:11434/api/generate"


def run_mcp_tool(server: str, tool: str, args: dict = None, timeout: float = 120.0) -> dict:
    """Run one MCP tool with strict lifecycle and bounded output (R2 runner).

    ``server`` is a bare filename inside mcp-servers: path traversal is
    refused.  Handshake initialize/initialized precedes tools/call id=2.
    """
    import sys
    if not server or "/" in server or "\\" in server or not server.endswith(".py"):
        return {"error": "invalid_server"}
    if not isinstance(tool, str) or not tool:
        return {"error": "invalid_tool"}
    payload = "\n".join(json.dumps(x) for x in (
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "fangbridge-orchestrator", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": tool, "arguments": args or {}}},
    )) + "\n"
    try:
        sys.path.insert(0, BASE)
        from fangbridge_proc import run_bounded
        r = run_bounded([sys.executable, f"{BASE}/{server}"],
                        timeout=max(0.1, min(float(timeout), 600.0)),
                        input_text=payload, output_cap=1_000_000)
    except Exception as e:
        return {"error": str(e)[:200]}
    if r["timed_out"]:
        return {"error": "timeout", "status": "outcome_unknown"}
    for line in r["stdout"].splitlines():
        try:
            resp = json.loads(line)
        except Exception:
            continue
        if resp.get("id") != 2:
            continue
        if "error" in resp:
            return {"error": str(resp["error"])[:300]}
        try:
            return json.loads(resp["result"]["content"][0]["text"])
        except Exception:
            return {"error": "protocol_error"}
    return {"error": "no response", "stderr": r["stderr"][:200]}


def auto_fix() -> dict:
    """Auto-fix: generate patches for simple issues."""
    # Check for fixable issues in logs
    debug_result = run_mcp_tool("fangbridge_auto_debug.py", "auto_debug", {"hours": 24})

    fixes_applied = 0
    for issue in debug_result.get("top_issues", []):
        analysis = issue.get("analysis", {})
        if analysis.get("confidence") == "high" and analysis.get("fix"):
            # For now, just log the suggested fix. Full auto-patch needs git safety.
            fixes_applied += 1

    return {"fixes_suggested": len(debug_result.get("top_issues", [])), "confidence_high": fixes_applied}

def auto_learn() -> dict:
    """Auto-learning: extract facts from L0 memory → L1."""
    try:
        # Read recent L0 entries
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        l0_entries = mem.get_l0(limit=20)

        facts_extracted = 0
        for entry in l0_entries:
            content = str(entry)[:200]
            # Use Ollama to extract facts
            try:
                prompt = f"Extract 1-3 key facts from this. Reply with bullet points:\n{content}"
                data = json.dumps({"model":"gemma3:1b","prompt":prompt,"stream":False}).encode()
                req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req, timeout=90) as r:
                    resp = json.loads(r.read())
                    facts = resp.get("response","")
                    if facts:
                        mem.store_l0(f"[auto-learned] {facts[:300]}", agent="ollama")
                        facts_extracted += 1
            except: pass

        return {"l0_scanned": len(l0_entries), "facts_extracted": facts_extracted}
    except Exception as e:
        return {"error": str(e)}

def auto_distill() -> dict:
    """Auto-distillation: compact old conversations."""
    try:
        from fangbridge.utils.compaction import ContextCompactor
        compactor = ContextCompactor(keep_last=3)

        # Get old conversations from memory
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        old_entries = mem.get_l2(limit=5)

        compacted = 0
        for entry in old_entries:
            if isinstance(entry, dict) and len(str(entry)) > 500:
                content = str(entry)[:1000]
                try:
                    prompt = f"Summarize this in 2-3 sentences:\n{content}"
                    data = json.dumps({"model":"gemma3:1b","prompt":prompt,"stream":False}).encode()
                    req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
                    with urllib.request.urlopen(req, timeout=90) as r:
                        resp = json.loads(r.read())
                        summary = resp.get("response","")
                        if summary:
                            mem.store_l0(f"[auto-distilled] {summary[:300]}", agent="ollama")
                            compacted += 1
                except: pass

        return {"entries_scanned": len(old_entries), "compacted": compacted}
    except Exception as e:
        return {"error": str(e)}

def auto_debate() -> dict:
    """Auto-debate: pre-calculate debate on open questions from memory."""
    try:
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        l0 = mem.get_l0(limit=10)

        # Find questions (lines ending with ?)
        questions = []
        for entry in l0:
            text = str(entry)
            if "?" in text and len(text) > 20:
                questions.append(text[:100])

        if questions:
            # Run debate on first question
            debate = run_mcp_tool("fangbridge_debate.py", "debate_run",
                                  {"topic": questions[0], "rounds": 1})
            return {"questions_found": len(questions), "debated": 1, "verdict": str(debate.get("verdict",""))[:200]}
        return {"questions_found": 0}
    except Exception as e:
        return {"error": str(e)}

def auto_debug_fn():
    return run_mcp_tool("fangbridge_auto_debug.py", "auto_debug", {"hours": 24})

def compact_offload():
    return run_mcp_tool("fangbridge_context_offloader.py", "summarize_offload")

# ─── ORCHESTRATOR ───
PRIORITY_TASKS = [
    ("health_pulse",   lambda: run_mcp_tool("fangbridge_hands_proactive.py","health_pulse"), 0),  # Always first: health check
    ("auto_debug",    auto_debug_fn,    1),   # Priority 1: errors first
    ("auto_audit",    lambda: run_mcp_tool("fangbridge_auto_audit.py","auto_audit"), 1),
    ("compact_offload", compact_offload, 2),   # Compact old offloaded files
    ("auto_fix",      auto_fix,      2),
    ("auto_learn",    auto_learn,    3),
    ("auto_distill",  auto_distill,  4),
    ("auto_debate",   auto_debate,   5),
]

def orchestrate(deadline_s: float = 600.0, cancel_event=None) -> dict:
    """Run autonomous tasks in priority order, cooperatively bounded.

    Cancellation/deadline are checked between tasks; a task already running
    is bounded by its own MCP/HTTP timeouts and is never killed in-process.
    """
    results = {}
    start = time.monotonic()
    hour = datetime.now().hour
    deadline_s = max(0.01, min(float(deadline_s), 3600.0))
    status = "completed"
    for name, task_fn, priority in PRIORITY_TASKS:
        if cancel_event is not None and cancel_event.is_set():
            status = "cancelled"
            results[name] = {"status": "skipped_cancelled"}
            continue
        if time.monotonic() - start >= deadline_s:
            status = "deadline_exceeded"
            results[name] = {"status": "skipped_deadline"}
            continue
        if hour >= 6 and hour < 18 and priority >= 4:
            results[name] = {"status": "skipped_daytime"}
            continue
        try:
            results[name] = task_fn()
        except Exception as e:
            results[name] = {"error": str(e)[:200]}
    return {
        "ts": time.time(), "hour": hour, "status": status,
        "mode": "overnight" if hour < 6 else "daytime",
        "tasks_completed": sum(1 for v in results.values()
                               if isinstance(v, dict)
                               and not str(v.get("status", "")).startswith("skipped")),
        "results": results,
        "elapsed_s": int(time.monotonic() - start),
        "token_cost": 0,
    }

def handle(req: dict) -> dict:
    method = req.get("method","")
    params = req.get("params",{})
    rid = req.get("id",1)

    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"orchestrate","description":"Run all autonomous tasks: debug + audit + fix + learn + distill + debate. 0 token cost. Runs during idle hours.",
             "inputSchema":{"type":"object","properties":{}}},
            {"name":"auto_learn","description":"Extract facts from L0 memory into L1 using Ollama (0 token)",
             "inputSchema":{"type":"object","properties":{}}},
            {"name":"auto_distill","description":"Compact old conversations using Ollama (0 token)",
             "inputSchema":{"type":"object","properties":{}}},
        ]}}

    if method == "tools/call":
        name = params.get("name","")
        if name == "orchestrate":
            result = orchestrate()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
        if name == "auto_learn":
            result = auto_learn()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}
        if name == "auto_distill":
            result = auto_distill()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}

    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
