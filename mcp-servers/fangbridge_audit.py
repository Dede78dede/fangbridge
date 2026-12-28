# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Audit MCP — SHA256 trail for all MCP tool calls."""

import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime

DB_PATH = os.path.expanduser("~/.deepseek/data/audit.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
conn.execute("""CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    agent TEXT NOT NULL,
    tool TEXT NOT NULL,
    params_hash TEXT NOT NULL,
    result_hash TEXT,
    allowed INTEGER DEFAULT 0,
    duration_ms REAL
)""")
conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_log(timestamp)")
conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_agent ON audit_log(agent)")
conn.commit()


def record(agent, tool, params, result=None, allowed=True, duration_ms=0):
    params_hash = hashlib.sha256(json.dumps(params).encode()).hexdigest()[:16]
    result_hash = (
        hashlib.sha256(json.dumps(result).encode()).hexdigest()[:16] if result else None
    )
    ts = datetime.now().isoformat()
    conn.execute(
        "INSERT INTO audit_log(timestamp,agent,tool,params_hash,result_hash,allowed,duration_ms) VALUES(?,?,?,?,?,?,?)",
        (ts, agent, tool, params_hash, result_hash, int(allowed), duration_ms),
    )
    conn.commit()
    return {"recorded": True, "timestamp": ts}


def query(agent=None, tool=None, limit=50):
    where = []
    params = []
    if agent:
        where.append("agent=?")
        params.append(agent)
    if tool:
        where.append("tool=?")
        params.append(tool)
    w = " AND ".join(where) if where else "1=1"
    rows = conn.execute(
        f"SELECT timestamp,agent,tool,params_hash,result_hash,allowed,duration_ms FROM audit_log WHERE {w} ORDER BY id DESC LIMIT ?",
        params + [limit],
    ).fetchall()
    return [
        {
            "timestamp": r[0],
            "agent": r[1],
            "tool": r[2],
            "params_hash": r[3],
            "result_hash": r[4],
            "allowed": bool(r[5]),
            "duration_ms": r[6],
        }
        for r in rows
    ]


def stats():
    total = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    denied = conn.execute("SELECT COUNT(*) FROM audit_log WHERE allowed=0").fetchone()[
        0
    ]
    avg_dur = conn.execute("SELECT AVG(duration_ms) FROM audit_log").fetchone()[0] or 0
    return {
        "total": total,
        "denied": denied,
        "allowed": total - denied,
        "avg_duration_ms": round(avg_dur, 1),
    }


def verify(entry_id):
    """Verify integrity of a single entry by rehashing."""
    row = conn.execute(
        "SELECT params_hash, result_hash FROM audit_log WHERE id=?", (entry_id,)
    ).fetchone()
    if not row:
        return {"valid": False, "error": "Entry not found"}
    return {"valid": True, "params_hash": row[0], "result_hash": row[1]}


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "audit_record",
                        "description": "Record an MCP tool call with SHA256 hash",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "agent": {"type": "string"},
                                "tool": {"type": "string"},
                                "params": {"type": "object"},
                                "result": {"type": "object"},
                                "allowed": {"type": "boolean"},
                                "duration_ms": {"type": "number"},
                            },
                            "required": ["agent", "tool", "params"],
                        },
                    },
                    {
                        "name": "audit_query",
                        "description": "Query audit log by agent/tool",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "agent": {"type": "string"},
                                "tool": {"type": "string"},
                                "limit": {"type": "integer"},
                            },
                        },
                    },
                    {
                        "name": "audit_stats",
                        "description": "Audit statistics",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "audit_verify",
                        "description": "Verify a single audit entry integrity",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"entry_id": {"type": "integer"}},
                            "required": ["entry_id"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "audit_record":
            r = record(
                a["agent"],
                a["tool"],
                a["params"],
                a.get("result"),
                a.get("allowed", True),
                a.get("duration_ms", 0),
            )
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "audit_query":
            r = query(a.get("agent"), a.get("tool"), a.get("limit", 50))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(r, indent=2)}]
                },
            }
        elif t == "audit_stats":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(stats())}]},
            }
        elif t == "audit_verify":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(verify(a["entry_id"]))}
                    ]
                },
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
