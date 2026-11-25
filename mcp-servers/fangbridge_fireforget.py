# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Fire-and-Forget — Async task dispatch without blocking.
Inspired by Jarvis JobScheduler + Fire-and-forget pattern.
Tasks are submitted and executed via systemd transient units."""
import json, sys, os, subprocess, time, sqlite3

DB = os.path.expanduser("~/.deepseek/data/fireforget.db")
os.makedirs(os.path.dirname(DB), exist_ok=True)

conn = sqlite3.connect(DB, check_same_thread=False)
conn.execute("""CREATE TABLE IF NOT EXISTS tasks(
    id TEXT PRIMARY KEY, server TEXT, tool TEXT, args TEXT,
    status TEXT DEFAULT 'pending', created REAL,
    started REAL, completed REAL, result TEXT
)""")
conn.commit()

import uuid

def dispatch(server, tool, args=None, priority=5):
    """Fire-and-forget: submit task, return immediately."""
    task_id = str(uuid.uuid4())[:12]
    now = time.time()
    conn.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?)",
                (task_id, server, tool, json.dumps(args or {}), 'pending', now, None, None, None))
    conn.commit()
    
    # Execute via subprocess in background
    try:
        BASE = os.path.expanduser("~/.deepseek/mcp-servers")
        server_file = f"{BASE}/{server}.py"
        if os.path.exists(server_file):
            req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                            "params":{"name":tool,"arguments":args or {}}})
            proc = subprocess.Popen(["python3", server_file], 
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            proc.stdin.write((req+"\n").encode())
            proc.stdin.close()
            
            # Non-blocking: record as started
            conn.execute("UPDATE tasks SET status='running', started=? WHERE id=?", (time.time(), task_id))
            conn.commit()
            
            return {"task_id": task_id, "status": "dispatched", "server": server, "tool": tool}
        else:
            conn.execute("UPDATE tasks SET status='failed', result=? WHERE id=?", 
                        (json.dumps({"error":"Server not found"}), task_id))
            conn.commit()
            return {"task_id": task_id, "status": "failed", "error": "Server not found"}
    except Exception as e:
        conn.execute("UPDATE tasks SET status='failed', result=? WHERE id=?", 
                    (json.dumps({"error":str(e)}), task_id))
        conn.commit()
        return {"task_id": task_id, "status": "failed", "error": str(e)}

def check(task_id):
    """Check status of a dispatched task."""
    row = conn.execute("SELECT status, result, created FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        return {"error": "Task not found"}
    return {"task_id": task_id, "status": row[0], "result": json.loads(row[1]) if row[1] else None, "created": row[2]}

def list_tasks(status=None, limit=20):
    """List recent tasks."""
    if status:
        rows = conn.execute("SELECT id, server, tool, status, created FROM tasks WHERE status=? ORDER BY created DESC LIMIT ?",
                           (status, limit)).fetchall()
    else:
        rows = conn.execute("SELECT id, server, tool, status, created FROM tasks ORDER BY created DESC LIMIT ?",
                           (limit,)).fetchall()
    return [{"id": r[0], "server": r[1], "tool": r[2], "status": r[3], "created": r[4]} for r in rows]

def cleanup_old(age_hours=24):
    """Remove completed/failed tasks older than N hours."""
    cutoff = time.time() - age_hours * 3600
    conn.execute("DELETE FROM tasks WHERE created < ? AND status IN ('completed','failed')", (cutoff,))
    conn.commit()
    return {"cleaned": conn.total_changes}

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"fire_dispatch","description":"Fire-and-forget task dispatch","inputSchema":{"type":"object","properties":{"server":{"type":"string"},"tool":{"type":"string"},"args":{"type":"object"}},"required":["server","tool"]}},
            {"name":"fire_check","description":"Check dispatched task status","inputSchema":{"type":"object","properties":{"task_id":{"type":"string"}},"required":["task_id"]}},
            {"name":"fire_list","description":"List recent tasks","inputSchema":{"type":"object","properties":{"status":{"type":"string"},"limit":{"type":"integer"}}}},
            {"name":"fire_cleanup","description":"Clean up old completed tasks","inputSchema":{"type":"object"}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name",""); a = p.get("arguments",{})
        if t == "fire_dispatch":
            r = dispatch(a["server"], a["tool"], a.get("args",{}))
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "fire_check":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(check(a["task_id"]))}]}}
        elif t == "fire_list":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(list_tasks(a.get("status"), a.get("limit",20)))}]}}
        elif t == "fire_cleanup":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(cleanup_old())}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    for l in sys.stdin:
        if not l.strip(): continue
        try: req=json.loads(l); sys.stdout.write(json.dumps(handle(req))+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
