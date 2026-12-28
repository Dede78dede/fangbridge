#!/usr/bin/env python3
"""FangBridge Memory Rules Engine — Query rules, priorities, decisions. 0€."""

import json
import os
import sqlite3

DB_PATH = os.path.expanduser("~/.deepseek/data/memory.db")


def get_rules(priority: str = None, category: str = None) -> dict:
    """Query rules by priority and/or category."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    query = "SELECT * FROM rules WHERE enabled=1"
    params = []
    if priority:
        query += " AND priority = ?"
        params.append(priority)
    if category:
        query += " AND category = ?"
        params.append(category)
    query += " ORDER BY priority, category"

    cursor = conn.execute(query, params)
    rules = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return {"total": len(rules), "rules": rules}


def check_rule_trigger(action: str, context: str = "") -> dict:
    """Check if any rule triggers for a given action."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.execute("SELECT * FROM rules WHERE enabled=1 AND trigger IS NOT NULL")
    triggered = []
    for r in cursor.fetchall():
        trigger = r["trigger"] or ""
        if any(word.lower() in context.lower() for word in trigger.split(" OR ")):
            conn.execute(
                "UPDATE rules SET last_triggered = strftime('%s','now'), trigger_count = trigger_count + 1 WHERE id = ?",
                (r["id"],),
            )
            triggered.append(
                {"priority": r["priority"], "rule": r["rule"], "action": r["action"]}
            )
    conn.commit()
    conn.close()
    return {"action": action, "triggered": len(triggered), "rules": triggered}


def get_priorities_status() -> dict:
    """Return all priority items with status."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    # Get rule stats
    cursor = conn.execute(
        "SELECT priority, COUNT(*) as count FROM rules WHERE enabled=1 GROUP BY priority"
    )
    rule_stats = {r["priority"]: r["count"] for r in cursor.fetchall()}

    # Get memory stats
    cursor = conn.execute("SELECT COUNT(*) FROM memories")
    mem_count = cursor.fetchone()[0]

    cursor = conn.execute("SELECT COUNT(*) FROM embedding_cache")
    emb_count = cursor.fetchone()[0]

    conn.close()

    return {
        "rules": {"total": sum(rule_stats.values()), "by_priority": rule_stats},
        "memories": mem_count,
        "embeddings_cached": emb_count,
        "db_size_mb": round(os.path.getsize(DB_PATH) / 1024 / 1024, 1),
    }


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
                        "name": "memory_rules",
                        "description": "Query active rules by priority (P0-P3) or category.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "priority": {"type": "string"},
                                "category": {"type": "string"},
                            },
                        },
                    },
                    {
                        "name": "memory_check_trigger",
                        "description": "Check which rules trigger for an action.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "action": {"type": "string"},
                                "context": {"type": "string"},
                            },
                            "required": ["action"],
                        },
                    },
                    {
                        "name": "memory_priorities",
                        "description": "Get priority matrix: rules, memories, cache stats.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})

        if name == "memory_rules":
            result = get_rules(args.get("priority"), args.get("category"))
        elif name == "memory_check_trigger":
            result = check_rule_trigger(args.get("action", ""), args.get("context", ""))
        elif name == "memory_priorities":
            result = get_priorities_status()
        else:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "error": {"code": -32601, "message": "Unknown"},
            }

        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "content": [{"type": "text", "text": json.dumps(result, indent=2)}]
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
