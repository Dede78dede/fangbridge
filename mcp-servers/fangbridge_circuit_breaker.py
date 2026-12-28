# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Circuit Breaker — Prevent cascading failures.
Inspired by Jarvis HierarchicalSandbox fallback chain.
States: CLOSED → OPEN (after N failures) → HALF_OPEN (after timeout)."""

import json
import os
import sqlite3
import sys
import time

DB = os.path.expanduser("~/.deepseek/data/circuit_breaker.db")
os.makedirs(os.path.dirname(DB), exist_ok=True)

conn = sqlite3.connect(DB, check_same_thread=False)
conn.execute("""CREATE TABLE IF NOT EXISTS breakers(
    name TEXT PRIMARY KEY, state TEXT DEFAULT 'CLOSED',
    failures INTEGER DEFAULT 0, last_failure REAL,
    open_since REAL, half_open_since REAL,
    success_streak INTEGER DEFAULT 0
)""")
conn.commit()

# Config
FAILURE_THRESHOLD = 3  # Open after 3 consecutive failures
OPEN_TIMEOUT = 30  # Stay OPEN for 30 seconds
SUCCESS_TO_CLOSE = 2  # Need 2 successes in HALF_OPEN to close

STATES = ["CLOSED", "OPEN", "HALF_OPEN"]


def init_breaker(name):
    conn.execute("INSERT OR IGNORE INTO breakers(name) VALUES(?)", (name,))
    conn.commit()


def state(name):
    """Get current breaker state."""
    row = conn.execute(
        "SELECT state, failures, last_failure FROM breakers WHERE name=?", (name,)
    ).fetchone()
    if not row:
        init_breaker(name)
        return "CLOSED", 0, 0
    return row[0], row[1], row[2]


def allow(name):
    """Check if request is allowed through the breaker. Returns True/False."""
    st, failures, last_fail = state(name)
    now = time.time()

    if st == "CLOSED":
        return True

    elif st == "OPEN":
        open_since = conn.execute(
            "SELECT open_since FROM breakers WHERE name=?", (name,)
        ).fetchone()[0]
        if now - (open_since or 0) > OPEN_TIMEOUT:
            # Transition to HALF_OPEN
            conn.execute(
                "UPDATE breakers SET state='HALF_OPEN', half_open_since=?, success_streak=0 WHERE name=?",
                (now, name),
            )
            conn.commit()
            return True
        return False

    elif st == "HALF_OPEN":
        # Single probe: half_open_since is the claim timestamp.  A stale
        # claim (>OPEN_TIMEOUT, probe outcome unknown) may be re-claimed.
        row = conn.execute(
            "SELECT half_open_since FROM breakers WHERE name=?", (name,)
        ).fetchone()
        claimed = (row[0] or 0) if row else 0
        if now - claimed > OPEN_TIMEOUT:
            conn.execute(
                "UPDATE breakers SET half_open_since=? WHERE name=?", (now, name))
            conn.commit()
            return True
        return False

    return True


def success(name):
    """Record a success. May close the breaker."""
    init_breaker(name)
    st, _, _ = state(name)
    if st == "HALF_OPEN":
        streak = (
            conn.execute(
                "SELECT success_streak FROM breakers WHERE name=?", (name,)
            ).fetchone()[0]
            + 1
        )
        if streak >= SUCCESS_TO_CLOSE:
            conn.execute(
                "UPDATE breakers SET state='CLOSED', failures=0, success_streak=0 WHERE name=?",
                (name,),
            )
        else:
            conn.execute(
                "UPDATE breakers SET success_streak=? WHERE name=?", (streak, name)
            )
        conn.commit()
    elif st == "CLOSED":
        conn.execute("UPDATE breakers SET failures=0 WHERE name=?", (name,))
        conn.commit()


def failure(name):
    """Record a failure. May open the breaker."""
    init_breaker(name)  # old code crashed on unknown name (fetchone None)
    now = time.time()
    conn.execute(
        "UPDATE breakers SET failures=failures+1, last_failure=? WHERE name=?",
        (now, name),
    )
    conn.commit()

    failures = conn.execute(
        "SELECT failures FROM breakers WHERE name=?", (name,)
    ).fetchone()[0]
    if failures >= FAILURE_THRESHOLD:
        conn.execute(
            "UPDATE breakers SET state='OPEN', open_since=? WHERE name=?", (now, name)
        )
        conn.commit()
        return True, "CIRCUIT OPEN — too many failures"
    return False, f"Failure {failures}/{FAILURE_THRESHOLD}"


def status(name=None):
    """Get status of one or all breakers."""
    if name:
        row = conn.execute(
            "SELECT state, failures, last_failure FROM breakers WHERE name=?", (name,)
        ).fetchone()
        return {"name": name, "state": row[0], "failures": row[1]} if row else None
    rows = conn.execute("SELECT name, state, failures FROM breakers").fetchall()
    return [{"name": r[0], "state": r[1], "failures": r[2]} for r in rows]


def reset(name=None):
    """Reset breaker(s)."""
    if name:
        conn.execute(
            "UPDATE breakers SET state='CLOSED', failures=0, success_streak=0 WHERE name=?",
            (name,),
        )
    else:
        conn.execute("UPDATE breakers SET state='CLOSED', failures=0, success_streak=0")
    conn.commit()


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
                        "name": "breaker_check",
                        "description": "Check if a circuit allows requests",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"name": {"type": "string"}},
                            "required": ["name"],
                        },
                    },
                    {
                        "name": "breaker_success",
                        "description": "Record success (may close breaker)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"name": {"type": "string"}},
                            "required": ["name"],
                        },
                    },
                    {
                        "name": "breaker_failure",
                        "description": "Record failure (may open breaker)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"name": {"type": "string"}},
                            "required": ["name"],
                        },
                    },
                    {
                        "name": "breaker_status",
                        "description": "Get all breaker statuses",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "breaker_reset",
                        "description": "Reset breaker(s)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"name": {"type": "string"}},
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t in ("breaker_check", "breaker_success", "breaker_failure") \
                and not isinstance(a.get("name"), str):
            return {"jsonrpc": "2.0", "id": rid,
                    "error": {"code": -32602, "message": "name required string"}}
        if t == "breaker_check":
            ok = allow(a["name"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"allowed": ok, "breaker": a["name"]}),
                        }
                    ]
                },
            }
        elif t == "breaker_success":
            success(a["name"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"recorded": "success", "breaker": a["name"]}
                            ),
                        }
                    ]
                },
            }
        elif t == "breaker_failure":
            opened, msg = failure(a["name"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"opened": opened, "message": msg, "breaker": a["name"]}
                            ),
                        }
                    ]
                },
            }
        elif t == "breaker_status":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(status())}]},
            }
        elif t == "breaker_reset":
            reset(a.get("name"))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"reset": "ok"})}]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for l in sys.stdin:
        if not l.strip():
            continue
        try:
            req = json.loads(l)
            sys.stdout.write(json.dumps(handle(req)) + "\n")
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
