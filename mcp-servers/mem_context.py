#!/usr/bin/env python3
"""mem_context — Active Engram bridge for DeepSeek TUI session continuity."""

import json
import os
import subprocess
import time

ENGRAM_BIN = "/home/linuxbrew/.linuxbrew/bin/engram"
CONTEXT_FILE = os.path.expanduser("~/.deepseek/data/.session_context.json")
os.makedirs(os.path.dirname(CONTEXT_FILE), exist_ok=True)


def search_engram(query: str, limit: int = 5) -> list[dict]:
    """Search Engram for relevant context."""
    try:
        r = subprocess.run(
            [ENGRAM_BIN, "search", query], capture_output=True, text=True, timeout=10
        )
        results = []
        for line in r.stdout.strip().split("\n")[:limit]:
            if line.strip():
                results.append({"title": line.strip(), "source": "engram"})
        return results
    except Exception:
        return []


def load_last_session() -> dict:
    """Load last session summary from Engram."""
    try:
        if os.path.exists(CONTEXT_FILE):
            with open(CONTEXT_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    return {"summary": "", "ts": 0, "topics": []}


def save_session(summary: str, topics: list = None):
    """Save current session to Engram."""
    data = {
        "summary": summary[:500],
        "ts": time.time(),
        "date": time.strftime("%Y-%m-%d %H:%M"),
        "topics": topics or [],
    }
    with open(CONTEXT_FILE, "w") as f:
        json.dump(data, f)
    try:
        subprocess.run(
            [
                ENGRAM_BIN,
                "save",
                "--title",
                f"Session {data['date']}",
                "--content",
                summary[:500],
                "--type",
                "session_summary",
                "--scope",
                "project",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception:
        pass


def mem_context() -> dict:
    """Get full context for DeepSeek TUI: last session + relevant Engram entries."""
    last = load_last_session()

    # Search Engram for relevant context based on last session topics
    related = []
    for topic in last.get("topics", [])[:3]:
        results = search_engram(topic, 3)
        related.extend(results)

    return {
        "last_session": {
            "summary": last.get("summary", ""),
            "date": last.get("date", ""),
            "topics": last.get("topics", []),
        },
        "engram_related": related[:10],
        "has_prior_context": bool(last.get("summary")),
        "token_cost": 0,
    }


def mem_save(decision: str, context: str = ""):
    """Save a decision to Engram."""
    title = f"Decision: {decision[:60]}"
    content = f"Context: {context[:200]}\nDecision: {decision[:300]}"
    try:
        subprocess.run(
            [
                ENGRAM_BIN,
                "save",
                "--title",
                title,
                "--content",
                content,
                "--type",
                "decision",
                "--scope",
                "project",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return True
    except Exception:
        return False


def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "mem_context",
                        "description": "Load session context + relevant Engram entries for TUI startup. 0 token.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "mem_save",
                        "description": "Save a decision/bugfix/discovery to Engram for cross-session memory.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "decision": {"type": "string"},
                                "context": {"type": "string"},
                            },
                            "required": ["decision"],
                        },
                    },
                    {
                        "name": "mem_session_summary",
                        "description": "Save end-of-session summary to Engram for next session continuity.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "summary": {"type": "string"},
                                "topics": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                            },
                            "required": ["summary"],
                        },
                    },
                ]
            },
        }

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        if name == "mem_context":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(mem_context())}]
                },
            }
        if name == "mem_save":
            ok = mem_save(args["decision"], args.get("context", ""))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"saved": ok})}]
                },
            }
        if name == "mem_session_summary":
            save_session(args["summary"], args.get("topics", []))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"saved": True})}]
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
