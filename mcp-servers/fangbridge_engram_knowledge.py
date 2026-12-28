#!/usr/bin/env python3
"""P4: Engram→Ollama Knowledge Extraction + TUI Session Bridge (P2+P5)."""

import json
import os
import subprocess
import time
import urllib.request

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
OLLAMA_URL = "http://localhost:11434/api/generate"
MARKER = os.path.expanduser("~/.deepseek/data/.last_engram_extraction")
SESSION_MARKER = os.path.expanduser("~/.deepseek/data/.last_session_summary")
os.makedirs(os.path.dirname(MARKER), exist_ok=True)


def get_engram_entries(limit: int = 10) -> list[dict]:
    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "engram_search", "arguments": {"query": "*"}},
            }
        )
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_engram_bridge.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=15,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
            except Exception:
                pass
        return []
    except Exception:
        return []


def extract_facts_with_ollama(text: str) -> list[str]:
    try:
        prompt = f"Extract 2-5 atomic facts. Reply with bullet points starting with -:\n{text[:500]}"
        data = json.dumps(
            {"model": "qwen2.5:0.5b", "prompt": prompt, "stream": False}
        ).encode()
        req = urllib.request.Request(
            OLLAMA_URL, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=90) as r:
            resp = json.loads(r.read())
            response = resp.get("response", "")
            facts = [
                line.strip("- ").strip()
                for line in response.split("\n")
                if line.strip().startswith("-")
            ]
            return facts[:5]
    except Exception:
        return []


def store_to_memory(content: str):
    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "memory_store",
                    "arguments": {
                        "content": f"[engram-knowledge] {content[:300]}",
                        "collection": "observation",
                        "tags": ["engram-extract"],
                    },
                },
            }
        )
        subprocess.run(
            ["python3", f"{BASE}/fangbridge_memory.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=10,
            env={**os.environ, "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", "")},
        )
    except Exception:
        pass


def engram_knowledge_extraction() -> dict:
    entries = get_engram_entries(10)
    processed = set()
    if os.path.exists(MARKER):
        with open(MARKER) as f:
            processed = set(f.read().strip().split("\n"))
    facts_total = 0
    entries_processed = 0
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        eid = entry.get("id", "")
        if eid in processed:
            continue
        text = entry.get("content", str(entry))[:500]
        facts = extract_facts_with_ollama(text)
        for fact in facts:
            if len(fact) > 5:
                store_to_memory(fact)
                facts_total += 1
        processed.add(eid)
        entries_processed += 1
        if entries_processed >= 5:
            break
    with open(MARKER, "w") as f:
        f.write("\n".join(processed))
    return {
        "entries_scanned": min(len(entries), 5),
        "entries_processed": entries_processed,
        "facts_extracted": facts_total,
        "token_cost": 0,
    }


# ─── Session Bridge (P2+P5) ───
def save_session_summary(summary: str) -> bool:
    try:
        subprocess.run(
            [
                "/home/linuxbrew/.linuxbrew/bin/engram",
                "save",
                "--title",
                f"Session {time.strftime('%Y-%m-%d %H:%M')}",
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
        with open(SESSION_MARKER, "w") as f:
            f.write(summary[:500])
        return True
    except Exception:
        return False


def load_last_session() -> str:
    try:
        if os.path.exists(SESSION_MARKER):
            with open(SESSION_MARKER) as f:
                return f.read()[:500]
    except Exception:
        pass
    return ""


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
                        "name": "engram_extract_knowledge",
                        "description": "Extract facts from Engram via Ollama -> FB Memory L1. 0 token.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "save_session",
                        "description": "Save session summary to Engram for cross-session continuity.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"summary": {"type": "string"}},
                            "required": ["summary"],
                        },
                    },
                    {
                        "name": "load_session",
                        "description": "Load last session summary.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        if name == "engram_extract_knowledge":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(engram_knowledge_extraction()),
                        }
                    ]
                },
            }
        if name == "save_session":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"saved": save_session_summary(args["summary"])}
                            ),
                        }
                    ]
                },
            }
        if name == "load_session":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"summary": load_last_session()}),
                        }
                    ]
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
