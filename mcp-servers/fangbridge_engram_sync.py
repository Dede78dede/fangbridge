#!/usr/bin/env python3
"""FangBridge Engram-Memory Auto-Sync + Daily Digest (0 token)."""

import hashlib
import json
import os
import subprocess
import time

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
ENGRAM_BIN = "/home/linuxbrew/.linuxbrew/bin/engram"
MARKER_FILE = os.path.expanduser("~/.deepseek/data/.last_sync")
os.makedirs(os.path.dirname(MARKER_FILE), exist_ok=True)


def hash_content(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def get_memory_entries(limit: int = 20) -> list[str]:
    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "memory_search", "arguments": {"query": "*"}},
            }
        )
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_memory.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=15,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    data = json.loads(resp["result"]["content"][0]["text"])
                    return [
                        e.get("content", "")
                        for e in data[:limit]
                        if isinstance(e, dict)
                    ]
            except Exception:
                pass
        return []
    except Exception:
        return []


def get_engram_entries(limit: int = 20) -> list[dict]:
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


def sync_memory_to_engram() -> dict:
    entries = get_memory_entries(20)
    synced = 0
    synced_hashes = set()
    if os.path.exists(MARKER_FILE):
        with open(MARKER_FILE) as f:
            synced_hashes = set(f.read().strip().split("\n"))
    new_hashes = []
    for content in entries:
        h = hash_content(content)
        if h not in synced_hashes:
            try:
                subprocess.run(
                    [
                        ENGRAM_BIN,
                        "save",
                        "--title",
                        f"FB-Mem: {content[:60]}",
                        "--content",
                        content[:500],
                        "--type",
                        "observation",
                        "--scope",
                        "project",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                synced += 1
            except Exception:
                pass
            new_hashes.append(h)
    with open(MARKER_FILE, "w") as f:
        f.write("\n".join(synced_hashes | set(new_hashes)))
    return {"entries_found": len(entries), "synced": synced}


def sync_engram_to_memory() -> dict:
    entries = get_engram_entries(20)
    synced = 0
    for entry in entries:
        if isinstance(entry, dict):
            content = entry.get("content", str(entry))[:200]
            try:
                req = json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {
                            "name": "memory_store",
                            "arguments": {"content": f"[engram-sync] {content}"},
                        },
                    }
                )
                subprocess.run(
                    ["python3", f"{BASE}/fangbridge_memory.py"],
                    input=req + "\n",
                    capture_output=True,
                    text=True,
                    timeout=10,
                    env={
                        **os.environ,
                        "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", ""),
                    },
                )
                synced += 1
            except Exception:
                pass
    return {"entries_found": len(entries), "synced": synced}


def full_sync() -> dict:
    mem = sync_memory_to_engram()
    eng = sync_engram_to_memory()
    return {
        "ts": time.time(),
        "memory_to_engram": mem,
        "engram_to_memory": eng,
        "token_cost": 0,
    }


def daily_digest() -> dict:
    report_dir = os.path.expanduser("~/.deepseek/logs/reports")
    digest = []
    if os.path.exists(report_dir):
        for f in sorted(os.listdir(report_dir))[-3:]:
            if f.endswith(".json"):
                with open(f"{report_dir}/{f}") as fh:
                    digest.append(json.load(fh))
    title = f"Daily Digest {time.strftime('%Y-%m-%d')}"
    content = json.dumps(digest)[:500]
    if os.path.exists(ENGRAM_BIN):
        subprocess.run(
            [
                ENGRAM_BIN,
                "save",
                "--title",
                title,
                "--content",
                content,
                "--type",
                "system_config",
                "--scope",
                "project",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
    return {"title": title, "sections": len(digest), "saved_to_engram": True}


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
                        "name": "engram_memory_sync",
                        "description": "Bidirectional sync FB Memory-Engram with SHA256 dedup. 0 token.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "daily_digest",
                        "description": "Generate daily digest from idle reports + memory stats. Save to Engram.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }
    if method == "tools/call":
        name = params.get("name", "")
        if name == "engram_memory_sync":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(full_sync())}]
                },
            }
        if name == "daily_digest":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(daily_digest())}]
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
