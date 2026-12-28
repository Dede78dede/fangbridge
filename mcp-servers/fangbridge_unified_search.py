# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Unified Search — Cross-layer index: Cache + Memory + DB + Engram.
Single query searches all 4 layers, merges results with RRF.
"""

import json
import os
import subprocess
import sys
import time

from fangbridge_rate_limiter import rate_check

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
ENGRAM_BIN = "/home/linuxbrew/.linuxbrew/bin/engram"
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")
ENV = {**os.environ}


def search_memory(query, top_k=5):
    """Search Memory v6 (SQLite FTS5+RRF)."""
    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "memory_search", "arguments": {"query": query}},
            }
        )
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_memory.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=15,
            env=ENV,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    results = json.loads(resp["result"]["content"][0]["text"])
                    return [
                        {
                            "id": m.get("id", "?"),
                            "content": m.get("content", "")[:200],
                            "score": m.get("score", 0),
                            "source": "memory",
                            "collection": m.get("collection", "?"),
                        }
                        for m in results[:top_k]
                    ]
            except Exception:
                pass
    except Exception:
        pass
    return []


def search_engram(query, top_k=3):
    """Search Engram (graph, persistent)."""
    if not os.path.exists(ENGRAM_BIN):
        return []
    try:
        r = subprocess.run(
            [ENGRAM_BIN, "search", query, "--limit", str(top_k), "--json"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        results = []
        try:
            d = json.loads(r.stdout)
            items = (
                d
                if isinstance(d, list)
                else d.get("results", d.get("observations", []))
            )
            for item in items[:top_k]:
                results.append(
                    {
                        "id": str(item.get("id", "?")),
                        "content": (item.get("content", "") or "")[:200],
                        "score": 0.5,
                        "source": "engram",
                        "type": item.get("type", ""),
                    }
                )
        except Exception:
            pass
        return results
    except Exception:
        return []


def search_db(query, top_k=3):
    """Search Datastore (SQLite structured)."""
    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "db_file_search", "arguments": {"query": query}},
            }
        )
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_db.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=15,
            env=ENV,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    data = json.loads(resp["result"]["content"][0]["text"])
                    if isinstance(data, list):
                        return [
                            {
                                "id": d.get("path", d.get("id", "?")),
                                "content": d.get("description", "")[:200],
                                "score": 0.3,
                                "source": "db",
                            }
                            for d in data[:top_k]
                        ]
            except Exception:
                pass
    except Exception:
        pass
    return []


def unified_search(query, top_k=10):
    """Search all 4 layers, merge with RRF."""
    results = {"query": query, "layers": {}, "fused": [], "ts": time.time()}

    # Search each layer in parallel-like sequence
    mem = search_memory(query, top_k)
    eng = search_engram(query, top_k)
    db = search_db(query, top_k)

    results["layers"]["memory"] = {"found": len(mem), "results": mem}
    results["layers"]["engram"] = {"found": len(eng), "results": eng}
    results["layers"]["db"] = {"found": len(db), "results": db}

    # RRF fusion across all layers
    all_rankings = [
        [r["id"] for r in mem],
        [r["id"] for r in eng],
        [r["id"] for r in db],
    ]

    rrf_scores = {}
    for ranking in all_rankings:
        for rank, mid in enumerate(ranking):
            rrf_scores[mid] = rrf_scores.get(mid, 0) + 1.0 / (60 + rank + 1)

    # Build fused results
    all_results = mem + eng + db
    by_id = {}
    for r in all_results:
        if r["id"] not in by_id:
            by_id[r["id"]] = r

    fused = []
    for mid, rrf_score in sorted(rrf_scores.items(), key=lambda x: -x[1]):
        if mid in by_id:
            r = by_id[mid].copy()
            r["rrf_score"] = round(rrf_score, 4)
            fused.append(r)

    results["fused"] = fused[:top_k]
    results["total_found"] = sum(len(r) for r in [mem, eng, db])

    return results


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if not rate_check(req.get("client_ip", "127.0.0.1")):
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "error": {"code": 429, "message": "Too Many Requests"},
        }
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "unified_search",
                        "description": "Search all layers: Memory+Engram+DB (RRF fusion)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "query": {"type": "string"},
                                "top_k": {"type": "integer"},
                            },
                            "required": ["query"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call" and req.get("params", {}).get("name") == "unified_search":
        p = req.get("params", {})
        a = p.get("arguments", {})
        r = unified_search(a["query"], a.get("top_k", 10))
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {"content": [{"type": "text", "text": json.dumps(r, indent=2)}]},
        }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            resp = handle(req)
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 0,
                        "error": {"code": -32000, "message": str(e)},
                    }
                )
                + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
