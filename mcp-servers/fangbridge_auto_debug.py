#!/usr/bin/env python3
"""FangBridge Auto-Debug — analisi log automatica con root cause via Ollama (0 token pay).

Fase 33: log reading is incremental (fang_log_tail.IncrementalLogReader,
persisted inode+offset per file, rotation/truncation handled).  The
orchestrator calls this repeatedly; it used to re-read every log file
from byte 0 each time (~33 MB).  Default now returns entries appended
since the previous call; pass full=True for the old whole-window scan.
"""
import json
import os
import time
import urllib.request

from fang_log_tail import IncrementalLogReader

LOG_DIR = os.environ.get("FB_LOG_DIR", os.path.expanduser("~/.deepseek/logs"))
STATE_PATH = os.environ.get(
    "FB_AUTO_DEBUG_STATE",
    os.path.expanduser("~/.deepseek/state/auto_debug_log_offsets.json"),
)
OLLAMA_URL = "http://localhost:11434/api/generate"


def _reader() -> IncrementalLogReader:
    return IncrementalLogReader(LOG_DIR, STATE_PATH)

def read_recent_logs(hours: int = 24, full: bool = False) -> list[dict]:
    """Log entries, newest first, capped at 50.

    Incremental by default: only entries appended since the previous
    call (first call reads the backlog once).  ``full=True`` re-scans
    the whole ``hours`` window without advancing the offsets.
    """
    reader = _reader()
    if full:
        return reader.read_full(hours=hours)
    return reader.read_new(hours=hours)


def classify_with_ollama(text: str) -> str:
    """Classify log entry using local Ollama."""
    try:
        prompt = f"Classify this log entry as ERROR, WARN, or INFO. Reply with one word:\n{text[:200]}"
        data = json.dumps({"model": "qwen2.5:0.5b", "prompt": prompt, "stream": False}).encode()
        req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.loads(r.read())
            return resp.get("response", "INFO").strip().upper()
    except Exception:
        return "UNKNOWN"

def analyze_error_with_ollama(error_text: str) -> dict:
    """Analyze error and suggest root cause + fix using Ollama."""
    try:
        prompt = f"""Analyze this error and suggest root cause and fix. Reply in JSON:
{{"root_cause":"...", "fix":"...", "confidence":"high|medium|low"}}

Error: {error_text[:500]}"""
        data = json.dumps({"model": "gemma3:1b", "prompt": prompt, "stream": False}).encode()
        req = urllib.request.Request(OLLAMA_URL, data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=90) as r:
            resp = json.loads(r.read())
            text = resp.get("response", "{}")
            # Extract JSON from response
            try:
                start = text.find("{")
                end = text.rfind("}") + 1
                return json.loads(text[start:end])
            except:
                return {"root_cause": text[:200], "fix": "manual review needed", "confidence": "low"}
    except Exception as e:
        return {"root_cause": f"analysis failed: {e}", "fix": "retry", "confidence": "low"}

def auto_debug(hours: int = 24, full: bool = False) -> dict:
    """Full auto-debug cycle over new (or, full=True, all recent) log entries."""
    entries = read_recent_logs(hours, full=full)
    errors = []
    warnings = []
    analyzed = 0

    for entry in entries[:30]:  # Analyze top 30
        text = str(entry.get("entry", ""))[:500]
        classification = classify_with_ollama(text)
        analyzed += 1

        if "ERROR" in classification:
            analysis = analyze_error_with_ollama(text)
            errors.append({"entry": text[:200], "analysis": analysis})
        elif "WARN" in classification:
            warnings.append(text[:200])

    # Find patterns (same error multiple times)
    error_patterns = {}
    for e in errors:
        key = e["entry"][:50]
        error_patterns[key] = error_patterns.get(key, 0) + 1

    recurring = {k: v for k, v in error_patterns.items() if v > 1}

    return {
        "ts": time.time(),
        "entries_scanned": len(entries),
        "incremental": not full,
        "analyzed": analyzed,
        "errors_found": len(errors),
        "warnings": len(warnings),
        "recurring_errors": len(recurring),
        "top_issues": errors[:5],
        "model_used": "qwen2.5:0.5b + gemma3:1b (0 token)",
    }

def handle(req: dict) -> dict:
    method = req.get("method","")
    params = req.get("params",{})
    rid = req.get("id",1)

    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"auto_debug","description":"Analyze new log entries (incremental offset/inode reader; full=true rescans the window) using local Ollama. Finds errors, classifies severity, suggests root cause and fix. 0 token cost.",
             "inputSchema":{"type":"object","properties":{"hours":{"type":"integer","default":24},"full":{"type":"boolean","default":False}}}},
        ]}}

    if method == "tools/call":
        name = params.get("name","")
        args = params.get("arguments",{})
        if name == "auto_debug":
            result = auto_debug(args.get("hours", 24), full=bool(args.get("full", False)))
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result)}]}}

    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
