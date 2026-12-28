# mypy: ignore-errors
#!/usr/bin/env python3
"""Fase82 Engram core slim: search/save sicuri; legacy sync solo FANG_ENGRAM_BRIDGE_FULL=1."""

import json
import os
import sqlite3
import re
import subprocess
import sys

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
ENGRAM_BIN = "/home/linuxbrew/.linuxbrew/bin/engram"
DB_PATH = os.path.expanduser("~/.deepseek/data/memory.db")
EC_TABLE = "embedding_cache"
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")


def log(msg):
    print(f"[bridge] {msg}", file=sys.stderr)


_SECRET_RE = re.compile(r"(?i)(api[_-]?key|token|secret|password|authorization)\s*[:=]\s*\S+|sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}")
_SAVE_TYPES = {"decision", "bugfix", "discovery", "pattern", "config", "preference", "observation"}

def engram_save(title, content, type="decision", project="fangbridge"):
    """Save durevole locale: limiti, no segreti, scope project."""
    title = str(title or "").strip()[:120]
    content = str(content or "").strip()[:2000]
    if not title or not content:
        return {"saved": False, "error": "title/content richiesti"}
    if _SECRET_RE.search(title + "\n" + content):
        return {"saved": False, "error": "contenuto con possibile segreto rifiutato"}
    if type not in _SAVE_TYPES:
        type = "observation"
    if not os.path.exists(ENGRAM_BIN):
        return {"saved": False, "error": "engram not found"}
    try:
        r = subprocess.run([ENGRAM_BIN, "save", title, content, "--type", type,
                            "--project", str(project)[:80], "--scope", "project"],
                           capture_output=True, text=True, timeout=10)
    except Exception as e:
        return {"saved": False, "error": str(e)[:160]}
    out = (r.stdout or r.stderr or "").strip()
    m = re.search(r"#(\d+)", out)
    return {"saved": r.returncode == 0, "id": m.group(1) if m else None,
            "title": title, "type": type, "project": str(project)[:80],
            "error": None if r.returncode == 0 else out[:160]}


def sync_e2m():
    """Engram→Memory: pull observations into semantic search."""
    if not os.path.exists(ENGRAM_BIN):
        return {"synced": 0, "error": "engram not found"}
    try:
        # Use HTTP API with multiple broad queries to catch all entries
        import urllib.parse as _up
        import urllib.request as _ur

        seen = set()
        obs = []
        for term in [
            "a",
            "e",
            "i",
            "o",
            "the",
            "memory",
            "saved",
            "fix",
            "session",
            "fangbridge",
            "test",
            "v5",
        ]:
            try:
                qs = _up.quote(term)
                r = _ur.urlopen(
                    _ur.Request(f"http://localhost:7437/search?q={qs}&limit=30"),
                    timeout=5,
                )
                data = json.loads(r.read())
                items = (
                    data
                    if isinstance(data, list)
                    else data.get("observations", data.get("results", []))
                )
                for item in items:
                    rid = str(item.get("id", "?"))
                    if rid not in seen:
                        seen.add(rid)
                        obs.append(
                            {
                                "id": rid,
                                "title": item.get("title", ""),
                                "content": (item.get("content", "") or "")[:500],
                            }
                        )
            except Exception:
                pass
        count = 0
        for o in obs[:50]:
            rid = str(o.get("id", "?"))
            title = o.get("title", "")
            content = (o.get("content", "") or "")[:500]
            req = json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "memory_store",
                        "arguments": {
                            "content": f"[Engram #{rid}] {title}: {content}",
                            "collection": "observation",
                            "tags": ["engram-sync"],
                        },
                    },
                }
            )
            r2 = subprocess.run(
                ["python3", f"{BASE}/fangbridge_memory.py"],
                input=req + "\n",
                capture_output=True,
                text=True,
                timeout=15,
                env={**os.environ, "GEMINI_API_KEY": GEM_KEY},
            )
            if '"result"' in r2.stdout:
                count += 1
        return {"synced": count, "engram_total": len(obs)}
    except Exception as e:
        return {"synced": 0, "error": str(e)[:100]}


def sync_m2e():
    """Memory→Engram: push stats snapshot."""
    if not os.path.exists(ENGRAM_BIN):
        return {"synced": False, "error": "engram not found"}
    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "memory_stats", "arguments": {}},
            }
        )
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_memory.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=15,
            env={**os.environ, "GEMINI_API_KEY": GEM_KEY},
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    s = json.loads(resp["result"]["content"][0]["text"])
                    summary = f"Memory v5: {s.get('total', 0)} total ({s.get('hippocampal', 0)} hip, {s.get('neocortical', 0)} neo)"
                    subprocess.run(
                        [
                            ENGRAM_BIN,
                            "save",
                            "Memory v5 snapshot",
                            summary,
                            "--type",
                            "system_config",
                            "--scope",
                            "project",
                        ],
                        capture_output=True,
                        text=True,
                        timeout=10,
                    )
                    return {
                        "total": s.get("total", 0),
                        "hip": s.get("hippocampal", 0),
                        "neo": s.get("neocortical", 0),
                        "synced": True,
                    }
            except Exception:
                pass
        return {"synced": False}
    except Exception as e:
        return {"synced": False, "error": str(e)}


def full_sync():
    return {"engram_to_memory": sync_e2m(), "memory_to_engram": sync_m2e()}


def engram_search(query, top_k=3):
    top_k = max(1, min(int(top_k or 3), 5))
    if not os.path.exists(ENGRAM_BIN):
        return []
    try:
        # Use HTTP API (engram serve must be running on :7437)
        import urllib.request as _ur

        qs = _ur.parse.quote(query)
        url = f"http://localhost:7437/search?q={qs}&limit={top_k}"
        r = _ur.urlopen(_ur.Request(url), timeout=10)
        data = json.loads(r.read())
        items = (
            data
            if isinstance(data, list)
            else data.get("results", data.get("observations", []))
        )
        results = []
        for item in items[:top_k]:
            results.append(
                {
                    "id": item.get("id", "?"),
                    "title": item.get("title", ""),
                    "content": (item.get("content", "") or "")[:200],
                    "type": item.get("type", ""),
                    "source": "engram",
                }
            )
        return results
    except Exception:
        # Fallback: CLI without --json
        try:
            r = subprocess.run(
                [ENGRAM_BIN, "search", query, "--limit", str(top_k)],
                capture_output=True,
                text=True,
                timeout=10,
            )
            results = []
            for line in r.stdout.split("\n"):
                if line.startswith("[") and "]" in line:
                    parts = line.split("]", 1)
                    if len(parts) > 1:
                        rest = parts[1].strip()
                        results.append(
                            {
                                "id": parts[0][1:],
                                "title": rest[:80],
                                "content": rest[:200],
                                "source": "engram",
                            }
                        )
            return results[:top_k]
        except Exception:
            return []


def persist_cache():
    # Fase 33: schema owned by fang_memory_index (model + last_access
    # columns, write-through cache in fangbridge_memory); this tool
    # only ensures the table exists with the current shape.
    try:
        from fang_memory_index import ensure_embedding_cache

        conn = sqlite3.connect(DB_PATH)
        ensure_embedding_cache(conn)
        conn.close()
        return {"persisted": True, "table": EC_TABLE}
    except Exception as e:
        return {"persisted": False, "error": str(e)}


def warm_cache():
    try:
        conn = sqlite3.connect(DB_PATH)
        rows = conn.execute(f"SELECT COUNT(*) FROM {EC_TABLE}").fetchone()
        conn.close()
        return {"warmed": rows[0] if rows else 0}
    except Exception:
        return {"warmed": 0}


def engram_to_memory(query=None, limit=5):
    """Fetch observations from Engram and store in FangBridge Memory."""
    try:
        import json
        import subprocess

        engram = "/home/linuxbrew/.linuxbrew/bin/engram"
        if query:
            r = subprocess.run(
                [engram, "search", query, "--limit", str(limit)],
                capture_output=True,
                text=True,
                timeout=10,
            )
        else:
            r = subprocess.run(
                [engram, "timeline", "--limit", str(limit)],
                capture_output=True,
                text=True,
                timeout=10,
            )
        if r.returncode != 0:
            return {"synced": 0, "error": "Engram search failed"}
        synced = 0
        lines_text = r.stdout.strip().split("\n")
        for line in lines_text[:limit]:
            if line.strip():
                store_req = json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {
                            "name": "memory_store",
                            "arguments": {"content": line.strip()[:2000]},
                        },
                    }
                )
                mem = subprocess.run(
                    [
                        "python3",
                        os.path.expanduser(
                            "~/.deepseek/mcp-servers/fangbridge_memory.py"
                        ),
                    ],
                    input=store_req + "\n",
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                if "result" in mem.stdout:
                    synced += 1
        return {"synced": synced, "from": "engram", "to": "memory"}
    except Exception as e:
        return {"synced": 0, "error": str(e)}


def full_bidirectional_sync():
    results = {}
    results["memory_to_engram"] = sync_m2e()
    results["engram_to_memory"] = engram_to_memory(query="FangBridge", limit=5)
    return {"bidirectional": True, "results": results}


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if m == "tools/list":
        tools = [
            {"name": "engram_search", "description": "Search Engram persistent memory, max 5 bounded results",
             "inputSchema": {"type": "object", "properties": {
                 "query": {"type": "string"}, "top_k": {"type": "integer"}},
                 "required": ["query"]}},
            {"name": "engram_save", "description": "Save durable decision/fact to Engram; no secrets, max 2000 chars",
             "inputSchema": {"type": "object", "properties": {
                 "title": {"type": "string"}, "content": {"type": "string"},
                 "type": {"type": "string"}}, "required": ["title", "content"]}},
        ]
        if os.environ.get("FANG_ENGRAM_BRIDGE_FULL") == "1":
            tools += [
                {"name": n, "description": "Legacy Engram sync/cache (full profile only)",
                 "inputSchema": {"type": "object", "properties": {
                     "query": {"type": "string"}, "limit": {"type": "integer"}}}}
                for n in ("engram_to_memory", "engram_bidirectional",
                          "engram_sync", "bridge_cache_persist",
                          "bridge_cache_warm", "bridge_full_sync")]
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": tools}}
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "engram_save":
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [
                {"type": "text", "text": json.dumps(engram_save(
                    a.get("title", ""), a.get("content", ""),
                    a.get("type", "decision")), indent=2)}]}}
        if t not in ("engram_search", "engram_save") and \
                os.environ.get("FANG_ENGRAM_BRIDGE_FULL") != "1":
            return {"jsonrpc": "2.0", "id": rid, "error": {
                "code": -32601, "message": "legacy tool disabled in core slim"}}
        if t == "engram_sync":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(full_sync(), indent=2)}
                    ]
                },
            }
        elif t == "engram_search":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(engram_search(a["query"], a.get("top_k", 3)), indent=2),
                        }
                    ]
                },
            }
        elif t == "bridge_cache_persist":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(persist_cache())}]
                },
            }
        elif t == "bridge_cache_warm":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(warm_cache())}]
                },
            }
        elif t == "bridge_full_sync":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(full_sync(), indent=2)}
                    ]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    log(f"Engram binary: {'✅' if os.path.exists(ENGRAM_BIN) else '❌'}")
    w = warm_cache()
    if w.get("warmed", 0) > 0:
        log(f"Embedding cache: {w['warmed']} entries warmed")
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
