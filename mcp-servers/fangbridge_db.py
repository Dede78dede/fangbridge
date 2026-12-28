# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge DB — Assistant Memory & State Management
Backed by Google Datastore (project: gen-lang-client-0694622420)
Kinds: context, tasks, files, snapshots, notes, decisions, rollback
"""

import base64
import hashlib
import json
import os
import sys
import time
import traceback
import urllib.parse
import urllib.request

SA_FILE = os.path.expanduser("~/.deepseek/firebase-service-account.json")
PROJECT = "gen-lang-client-0694622420"

_token_cache = None
_token_expiry = 0


def log(msg):
    print(f"[fangdb] {msg}", file=sys.stderr)


def get_token() -> str:
    global _token_cache, _token_expiry
    if _token_cache and time.time() < _token_expiry - 60:
        return _token_cache
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding

        with open(SA_FILE) as f:
            sa = json.load(f)
        header = (
            base64.urlsafe_b64encode(
                json.dumps({"alg": "RS256", "typ": "JWT"}).encode()
            )
            .rstrip(b"=")
            .decode()
        )
        now = int(time.time())
        payload = (
            base64.urlsafe_b64encode(
                json.dumps(
                    {
                        "iss": sa["client_email"],
                        "scope": "https://www.googleapis.com/auth/cloud-platform https://www.googleapis.com/auth/datastore",
                        "aud": sa["token_uri"],
                        "exp": now + 3600,
                        "iat": now,
                    }
                ).encode()
            )
            .rstrip(b"=")
            .decode()
        )
        key = serialization.load_pem_private_key(
            sa["private_key"].encode(), password=None
        )
        sig_bytes = key.sign(
            f"{header}.{payload}".encode(), padding.PKCS1v15(), hashes.SHA256()
        )
        sig = base64.urlsafe_b64encode(sig_bytes).rstrip(b"=").decode()
        jwt = f"{header}.{payload}.{sig}"
        data = urllib.parse.urlencode(
            {
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": jwt,
            }
        ).encode()
        req = urllib.request.Request(
            sa["token_uri"],
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            _token_cache = json.loads(resp.read().decode())["access_token"]
            _token_expiry = now + 3600
            return _token_cache
    except Exception as e:
        log(f"Token error: {e}")
        return None


def datastore_api(
    method: str,
    kind: str,
    name: str = "",
    data: dict | None = None,
    query: dict | None = None,
) -> dict:
    token = get_token()
    if not token:
        return {"error": "No token"}
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    if method == "set":
        props = {}
        for k, v in (data or {}).items():
            if isinstance(v, str):
                props[k] = {"stringValue": v[:1500]}  # Max 1500 chars
            elif isinstance(v, (int, float)):
                props[k] = {"integerValue" if isinstance(v, int) else "doubleValue": v}
            elif isinstance(v, bool):
                props[k] = {"booleanValue": v}
            else:
                props[k] = {"stringValue": str(v)[:1500]}
        body = {
            "mode": "NON_TRANSACTIONAL",
            "mutations": [
                {
                    "upsert": {
                        "key": {"path": [{"kind": kind, "name": name}]},
                        "properties": props,
                    }
                }
            ],
        }
        url = f"https://datastore.googleapis.com/v1/projects/{PROJECT}:commit"
    elif method == "query":
        body = {
            "query": {
                "kind": [{"name": kind}],
                **(query or {}),
                "limit": query.get("limit", 50) if query else 50,
            }
        }
        url = f"https://datastore.googleapis.com/v1/projects/{PROJECT}:runQuery"
    elif method == "delete":
        body = {
            "mode": "NON_TRANSACTIONAL",
            "mutations": [
                {"delete": {"key": {"path": [{"kind": kind, "name": name}]}}}
            ],
        }
        url = f"https://datastore.googleapis.com/v1/projects/{PROJECT}:commit"
    else:
        return {"error": f"Unknown method: {method}"}

    try:
        req = urllib.request.Request(
            url, data=json.dumps(body).encode(), headers=headers, method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode())

        if method == "set" or method == "delete":
            return {"ok": True, "kind": kind, "name": name}
        elif method == "query":
            entities = []
            for er in result.get("batch", {}).get("entityResults", []):
                props_raw = er.get("entity", {}).get("properties", {})
                props = {}
                for k, v in props_raw.items():
                    for vt in [
                        "stringValue",
                        "integerValue",
                        "doubleValue",
                        "booleanValue",
                    ]:
                        if vt in v:
                            props[k] = v[vt]
                            break
                key_path = er.get("entity", {}).get("key", {}).get("path", [{}])
                entities.append(
                    {
                        "name": key_path[-1].get("name", key_path[-1].get("id", "?")),
                        "properties": props,
                    }
                )
            return {"entities": entities, "count": len(entities)}
        return {"ok": True}
    except urllib.error.HTTPError as e:
        err = json.loads(e.read().decode())
        return {"error": err.get("error", {}).get("message", str(e))}
    except Exception as e:
        return {"error": str(e)}


# ─── HIGH-LEVEL OPERATIONS ───


def context_save(session_id: str, summary: str, data: dict) -> dict:
    """Save conversation context snapshot."""
    return datastore_api(
        "set",
        "fangbridge_context",
        session_id,
        {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "summary": summary[:1500],
            "token_count": str(data.get("tokens", 0)),
            "compact_level": str(data.get("level", 0)),
            "key_files": json.dumps(data.get("files", []))[:1500],
        },
    )


def context_load(session_id: str = "") -> dict:
    """Load recent context snapshots."""
    if session_id:
        # Single entity lookup via query
        q = {
            "filter": {
                "propertyFilter": {
                    "property": {"name": "__key__"},
                    "op": "EQUAL",
                    "value": {
                        "keyValue": {
                            "path": [{"kind": "fangbridge_context", "name": session_id}]
                        }
                    },
                }
            }
        }
        return datastore_api("query", "fangbridge_context", query=q)
    return datastore_api(
        "query",
        "fangbridge_context",
        query={
            "limit": 5,
            "order": [{"property": {"name": "timestamp"}, "direction": "DESCENDING"}],
        },
    )


def task_write(
    task_id: str,
    title: str,
    status: str = "pending",
    priority: int = 0,
    parent: str = "",
) -> dict:
    """Create or update a task."""
    return datastore_api(
        "set",
        "fangbridge_tasks",
        task_id,
        {
            "title": title,
            "status": status,
            "priority": str(priority),
            "parent": parent,
            "created": time.strftime("%Y-%m-%d %H:%M:%S"),
            "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
    )


def task_list(status: str = "", limit: int = 20) -> dict:
    """List tasks, optionally filtered by status."""
    if status:
        q = {
            "filter": {
                "propertyFilter": {
                    "property": {"name": "status"},
                    "op": "EQUAL",
                    "value": {"stringValue": status},
                }
            },
            "limit": limit,
        }
        return datastore_api("query", "fangbridge_tasks", query=q)
    return datastore_api("query", "fangbridge_tasks", query={"limit": limit})


def file_index(path: str, description: str = "", tags: str = "") -> dict:
    """Index a file in the database."""
    file_id = hashlib.md5(path.encode()).hexdigest()[:12]
    try:
        stat = os.stat(os.path.expanduser(path))
        size = str(stat.st_size)
        modified = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime))
    except Exception:
        size = "0"
        modified = time.strftime("%Y-%m-%d %H:%M:%S")
    return datastore_api(
        "set",
        "fangbridge_files",
        file_id,
        {
            "path": path,
            "size": size,
            "modified": modified,
            "description": description,
            "tags": tags,
        },
    )


def file_search(query_str: str) -> dict:
    """Search indexed files by name or tag."""
    # Simple: load all and filter (Datastore doesn't support full-text search)
    result = datastore_api("query", "fangbridge_files", query={"limit": 100})
    if "entities" in result:
        matching = [
            e
            for e in result["entities"]
            if query_str.lower()
            in (
                e["properties"].get("path", "")
                + e["properties"].get("description", "")
                + e["properties"].get("tags", "")
            ).lower()
        ]
        return {"entities": matching[:20], "count": len(matching)}
    return result


def snapshot_write(snapshot_id: str, description: str, data: dict) -> dict:
    """Save system state snapshot."""
    return datastore_api(
        "set",
        "fangbridge_snapshots",
        snapshot_id,
        {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "description": description,
            "ram_mb": str(data.get("ram_mb", 0)),
            "disk_gb": str(data.get("disk_gb", 0)),
            "packages": str(data.get("packages", 0)),
            "services": str(data.get("services", 0)),
        },
    )


def snapshot_list(limit: int = 10) -> dict:
    return datastore_api(
        "query",
        "fangbridge_snapshots",
        query={
            "limit": limit,
            "order": [{"property": {"name": "timestamp"}, "direction": "DESCENDING"}],
        },
    )


def note_write(
    note_id: str, title: str, content: str, tags: str = "", pinned: bool = False
) -> dict:
    """Save a note/appunto."""
    return datastore_api(
        "set",
        "fangbridge_notes",
        note_id,
        {
            "title": title,
            "content": content[:1500],
            "tags": tags,
            "pinned": "true" if pinned else "false",
            "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
    )


def note_list(tag: str = "", limit: int = 20) -> dict:
    result = datastore_api("query", "fangbridge_notes", query={"limit": 50})
    if "entities" in result and tag:
        matching = [
            e
            for e in result["entities"]
            if tag.lower() in e["properties"].get("tags", "").lower()
        ]
        return {"entities": matching, "count": len(matching)}
    return result


def decision_write(
    decision_id: str, title: str, context: str, decision: str, consequences: str = ""
) -> dict:
    """Record an architectural decision."""
    return datastore_api(
        "set",
        "fangbridge_decisions",
        decision_id,
        {
            "title": title,
            "context": context[:1500],
            "decision": decision[:1500],
            "consequences": consequences[:1500],
            "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
    )


def decision_list(limit: int = 20) -> dict:
    return datastore_api(
        "query",
        "fangbridge_decisions",
        query={
            "limit": limit,
            "order": [{"property": {"name": "date"}, "direction": "DESCENDING"}],
        },
    )


def rollback_record(file_path: str, action: str, previous_hash: str = "") -> dict:
    """Record a file change for potential rollback."""
    rollback_id = hashlib.md5(f"{file_path}{time.time()}".encode()).hexdigest()[:12]
    return datastore_api(
        "set",
        "fangbridge_rollback",
        rollback_id,
        {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "file_path": file_path,
            "action": action,
            "previous_hash": previous_hash,
            "restored": "false",
        },
    )


def rollback_list(limit: int = 20) -> dict:
    return datastore_api(
        "query",
        "fangbridge_rollback",
        query={
            "limit": limit,
            "order": [{"property": {"name": "timestamp"}, "direction": "DESCENDING"}],
        },
    )


# ─── MCP HANDLER ───
TOOLS = {
    "db_context_save": lambda a: context_save(
        a["session_id"], a["summary"], a.get("data", {})
    ),
    "db_context_load": lambda a: context_load(a.get("session_id", "")),
    "db_task_write": lambda a: task_write(
        a["task_id"],
        a["title"],
        a.get("status", "pending"),
        a.get("priority", 0),
        a.get("parent", ""),
    ),
    "db_task_list": lambda a: task_list(a.get("status", ""), a.get("limit", 20)),
    "db_file_index": lambda a: file_index(
        a["path"], a.get("description", ""), a.get("tags", "")
    ),
    "db_file_search": lambda a: file_search(a["query"]),
    "db_snapshot_write": lambda a: snapshot_write(
        a["snapshot_id"], a["description"], a.get("data", {})
    ),
    "db_snapshot_list": lambda a: snapshot_list(a.get("limit", 10)),
    "db_note_write": lambda a: note_write(
        a["note_id"],
        a["title"],
        a["content"],
        a.get("tags", ""),
        a.get("pinned", False),
    ),
    "db_note_list": lambda a: note_list(a.get("tag", ""), a.get("limit", 20)),
    "db_decision_write": lambda a: decision_write(
        a["decision_id"],
        a["title"],
        a["context"],
        a["decision"],
        a.get("consequences", ""),
    ),
    "db_decision_list": lambda a: decision_list(a.get("limit", 20)),
    "db_rollback_record": lambda a: rollback_record(
        a["file_path"], a["action"], a.get("previous_hash", "")
    ),
    "db_rollback_list": lambda a: rollback_list(a.get("limit", 20)),
    "db_status": lambda a: {
        "project": PROJECT,
        "token_ok": bool(get_token()),
        "kinds": [
            "context",
            "tasks",
            "files",
            "snapshots",
            "notes",
            "decisions",
            "rollback",
        ],
    },
}

TOOL_SCHEMAS = {
    "db_context_save": {
        "session_id": {"type": "string"},
        "summary": {"type": "string"},
        "data": {"type": "object"},
    },
    "db_context_load": {"session_id": {"type": "string"}},
    "db_task_write": {
        "task_id": {"type": "string"},
        "title": {"type": "string"},
        "status": {"type": "string"},
        "priority": {"type": "integer"},
        "parent": {"type": "string"},
    },
    "db_task_list": {"status": {"type": "string"}, "limit": {"type": "integer"}},
    "db_file_index": {
        "path": {"type": "string"},
        "description": {"type": "string"},
        "tags": {"type": "string"},
    },
    "db_file_search": {"query": {"type": "string"}},
    "db_snapshot_write": {
        "snapshot_id": {"type": "string"},
        "description": {"type": "string"},
        "data": {"type": "object"},
    },
    "db_snapshot_list": {"limit": {"type": "integer"}},
    "db_note_write": {
        "note_id": {"type": "string"},
        "title": {"type": "string"},
        "content": {"type": "string"},
        "tags": {"type": "string"},
        "pinned": {"type": "boolean"},
    },
    "db_note_list": {"tag": {"type": "string"}, "limit": {"type": "integer"}},
    "db_decision_write": {
        "decision_id": {"type": "string"},
        "title": {"type": "string"},
        "context": {"type": "string"},
        "decision": {"type": "string"},
        "consequences": {"type": "string"},
    },
    "db_decision_list": {"limit": {"type": "integer"}},
    "db_rollback_record": {
        "file_path": {"type": "string"},
        "action": {"type": "string"},
        "previous_hash": {"type": "string"},
    },
    "db_rollback_list": {"limit": {"type": "integer"}},
    "db_status": {},
}


def handle_request(request: dict) -> dict:
    method = request.get("method", "")
    req_id = request.get("id", 0)
    if method == "tools/list":
        tools = []
        for name, schema in TOOL_SCHEMAS.items():
            props = {
                k: {"type": v.get("type", "string"), "description": k}
                for k, v in schema.items()
            }
            reqs = list(schema.keys())
            tools.append(
                {
                    "name": name,
                    "description": f"FangDB: {name.replace('db_', '').replace('_', ' ').title()}",
                    "inputSchema": {
                        "type": "object",
                        "properties": props,
                        "required": reqs[:2],
                    },
                }
            )
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}
    elif method == "tools/call":
        params = request.get("params", {})
        tool_name = params.get("name", "")
        args = params.get("arguments", {})
        if tool_name in TOOLS:
            try:
                result = TOOLS[tool_name](args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {"type": "text", "text": json.dumps(result, indent=2)}
                        ]
                    },
                }
            except Exception as e:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {"type": "text", "text": json.dumps({"error": str(e)})}
                        ]
                    },
                }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": "Method not found"},
    }


def main() -> None:
    log(f"FangBridge DB started (project: {PROJECT})")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            response = handle_request(request)
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
        except Exception as e:
            log(f"Error: {traceback.format_exc()}")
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

    run_legacy_loop(handle_request)
