# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge JWT Auth — Multi-tenant security, zero deps."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import sys
import time

DB = os.path.expanduser("~/.deepseek/data/auth.db")
S = os.environ.get("FB_SECRET", "")
if not S:
    try:
        with open(os.path.expanduser("~/.config/fangbridge/secrets.env"), encoding="utf-8") as _fh:
            for _line in _fh:
                if _line.startswith("FB_SECRET="):
                    S = _line.split("=", 1)[1].strip().strip(chr(34)).strip(chr(39))
    except OSError:
        S = ""
os.makedirs(os.path.dirname(DB), exist_ok=True)
c = sqlite3.connect(DB)
c.execute(
    "CREATE TABLE IF NOT EXISTS api_keys(key_hash TEXT PRIMARY KEY,tenant_id TEXT,role TEXT DEFAULT 'viewer',created_at REAL,expires_at REAL,revoked INTEGER DEFAULT 0)"
)
c.execute(
    "CREATE TABLE IF NOT EXISTS tenants(tenant_id TEXT PRIMARY KEY,name TEXT,created_at REAL)"
)
c.commit()


def _h(s):
    return hashlib.sha256(s.encode()).hexdigest()


def b64e(d):
    return base64.urlsafe_b64encode(d).rstrip(b"=").decode()


def b64d(s):
    s += "=" * (4 - len(s) % 4)
    return base64.urlsafe_b64decode(s)


def create_jwt(tid, role="viewer", ttl=3600):
    if not S:
        raise RuntimeError("FB_SECRET not configured (fail-closed)")
    h = b64e(json.dumps({"alg": "HS256"}).encode())
    n = int(time.time())
    p = b64e(json.dumps({"tid": tid, "role": role, "iat": n, "exp": n + ttl}).encode())
    s = b64e(hmac.new(S.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest())
    return f"{h}.{p}.{s}"


def verify_jwt(t):
    if not S:
        return None
    try:
        h, p, s = t.split(".")
        if json.loads(_d(h)).get("alg") != "HS256":
            return None
        e = b64e(hmac.new(S.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(s, e):
            return None
        d = json.loads(b64d(p))
        if d.get("exp", 0) < time.time():
            return None
        return d
    except Exception:
        return None


def create_key(tid, role="viewer"):
    r = "fb_" + secrets.token_urlsafe(32)
    k = _h(r)
    n = time.time()
    c.execute(
        "INSERT OR REPLACE INTO api_keys VALUES(?,?,?,?,?,?)",
        (k, tid, role, n, n + 86400 * 365, 0),
    )
    c.commit()
    return {"key": r, "tenant": tid, "role": role}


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
                        "name": "auth_create_key",
                        "description": "Create API key",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"tenant_id": {"type": "string"}},
                            "required": ["tenant_id"],
                        },
                    },
                    {
                        "name": "auth_create_jwt",
                        "description": "Create JWT token",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"tenant_id": {"type": "string"}},
                            "required": ["tenant_id"],
                        },
                    },
                    {
                        "name": "auth_verify",
                        "description": "Verify token",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"token": {"type": "string"}},
                            "required": ["token"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "auth_create_key":
            r = create_key(a["tenant_id"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "auth_create_jwt":
            r = create_jwt(a["tenant_id"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"token": r})}]
                },
            }
        elif t == "auth_verify":
            v = verify_jwt(a["token"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps({"valid": v is not None})}
                    ]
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
            r = json.loads(l)
            sys.stdout.write(json.dumps(handle(r)) + "\n")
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
