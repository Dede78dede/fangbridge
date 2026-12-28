# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Google Cloud MCP Server v2
Project: gen-lang-client-0694622420
Auth: Service Account (firebase-adminsdk) + Browser Key
APIs: Drive, Gmail, Calendar, Tasks, Datastore, Firestore, Custom Search
"""

import base64
import json
import os
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

# Credentials
SA_FILE = os.path.expanduser("~/.deepseek/firebase-service-account.json")
GOOGLE_TOKEN = os.environ.get("GOOGLE_CLOUD_KEY", "")
BROWSER_KEY = os.environ.get("FIREBASE_BROWSER_KEY", "")
FIRESTORE_PROJECT = os.environ.get("FIRESTORE_PROJECT", "gen-lang-client-0694622420")
CUSTOM_SEARCH_CX = os.environ.get("GOOGLE_CSE_CX", "")

_token_cache = None
_token_expiry = 0


def log(msg):
    print(f"[google] {msg}", file=sys.stderr)


def get_sa_token() -> str | None:
    """Generate OAuth2 token from service account JSON."""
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
        log(f"SA token error: {e}")
        return None


def api_call(
    url: str, method: str = "GET", body: dict | None = None, auth: str = "sa"
) -> dict | None:
    headers = {"Content-Type": "application/json"}
    if auth == "sa":
        token = get_sa_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
    elif auth == "oauth":
        headers["Authorization"] = f"Bearer {GOOGLE_TOKEN}"
    elif auth == "key":
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}key={BROWSER_KEY}"
    try:
        data = json.dumps(body).encode() if body else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        err_body = e.read().decode()[:300]
        log(f"HTTP {e.code}: {err_body}")
        return {"error": f"HTTP {e.code}", "detail": err_body}
    except Exception as e:
        log(f"Exception: {e}")
        return {"error": str(e)}


# ─── DRIVE ───
def drive_list(page_size: int = 10) -> dict:
    return api_call(
        f"https://www.googleapis.com/drive/v3/files?pageSize={page_size}&fields=files(id,name,mimeType,size,modifiedTime)",
        auth="oauth",
    )


def drive_get(file_id: str) -> dict:
    return api_call(
        f"https://www.googleapis.com/drive/v3/files/{file_id}?fields=id,name,mimeType,size,modifiedTime,webViewLink",
        auth="oauth",
    )


# ─── DATASTORE (funzionante subito!) ───
def datastore_set(kind: str, name: str, data: dict) -> dict:
    """Insert/update entity in Datastore. Works with Datastore Mode."""
    props = {}
    for k, v in data.items():
        if isinstance(v, str):
            props[k] = {"stringValue": v}
        elif isinstance(v, (int, float)):
            props[k] = {"integerValue" if isinstance(v, int) else "doubleValue": v}
        elif isinstance(v, bool):
            props[k] = {"booleanValue": v}
        else:
            props[k] = {"stringValue": str(v)}
    mutation = {
        "insert": {"key": {"path": [{"kind": kind, "name": name}]}, "properties": props}
    }
    return api_call(
        f"https://datastore.googleapis.com/v1/projects/{FIRESTORE_PROJECT}:commit",
        method="POST",
        body={"mode": "NON_TRANSACTIONAL", "mutations": [mutation]},
        auth="sa",
    )


def datastore_query(kind: str, limit: int = 10) -> dict:
    """Query entities from Datastore."""
    query = {"query": {"kind": [{"name": kind}], "limit": limit}}
    resp = api_call(
        f"https://datastore.googleapis.com/v1/projects/{FIRESTORE_PROJECT}:runQuery",
        method="POST",
        body=query,
        auth="sa",
    )
    if resp and "batch" in resp:
        results = []
        for er in resp["batch"].get("entityResults", []):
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
            results.append(
                {
                    "name": key_path[-1].get("name", key_path[-1].get("id", "?")),
                    "properties": props,
                }
            )
        return {"entities": results}
    return resp or {}


# ─── GMAIL, CALENDAR, TASKS ───
def gmail_profile() -> dict:
    return api_call(
        "https://gmail.googleapis.com/gmail/v1/users/me/profile", auth="oauth"
    )


def gmail_list(max_results: int = 5) -> dict:
    return api_call(
        f"https://gmail.googleapis.com/gmail/v1/users/me/messages?maxResults={max_results}",
        auth="oauth",
    )


def gmail_get(msg_id: str) -> dict:
    return api_call(
        f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{msg_id}?format=full",
        auth="oauth",
    )


def calendar_list() -> dict:
    return api_call(
        "https://www.googleapis.com/calendar/v3/users/me/calendarList", auth="oauth"
    )


def calendar_events(calendar_id: str = "primary", max_results: int = 10) -> dict:
    return api_call(
        f"https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events?maxResults={max_results}&orderBy=startTime&singleEvents=true",
        auth="oauth",
    )


def tasks_lists() -> dict:
    return api_call(
        "https://tasks.googleapis.com/tasks/v1/users/@me/lists", auth="oauth"
    )


def tasks_list(tasklist_id: str = "@default") -> dict:
    return api_call(
        f"https://tasks.googleapis.com/tasks/v1/lists/{tasklist_id}/tasks?maxResults=20",
        auth="oauth",
    )


def tasks_create(tasklist_id: str, title: str, notes: str = "") -> dict:
    return api_call(
        f"https://tasks.googleapis.com/tasks/v1/lists/{tasklist_id}/tasks",
        method="POST",
        body={"title": title, "notes": notes},
        auth="oauth",
    )


# ─── CUSTOM SEARCH ───
def custom_search(query: str, num: int = 5) -> dict:
    if not CUSTOM_SEARCH_CX:
        return {"error": "GOOGLE_CSE_CX not set"}
    url = f"https://www.googleapis.com/customsearch/v1?key={BROWSER_KEY}&cx={CUSTOM_SEARCH_CX}&q={urllib.parse.quote(query)}&num={num}"
    return api_call(url, auth="key")


# ─── TOOLS ───
TOOLS = {
    "google_drive_list": lambda a: drive_list(a.get("page_size", 10)),
    "google_drive_get": lambda a: drive_get(a["file_id"]),
    "google_gmail_profile": lambda a: gmail_profile(),
    "google_gmail_list": lambda a: gmail_list(a.get("max_results", 5)),
    "google_gmail_get": lambda a: gmail_get(a["msg_id"]),
    "google_calendar_list": lambda a: calendar_list(),
    "google_calendar_events": lambda a: calendar_events(
        a.get("calendar_id", "primary"), a.get("max_results", 10)
    ),
    "google_tasks_lists": lambda a: tasks_lists(),
    "google_tasks_list": lambda a: tasks_list(a.get("tasklist_id", "@default")),
    "google_tasks_create": lambda a: tasks_create(
        a["tasklist_id"], a["title"], a.get("notes", "")
    ),
    "google_search": lambda a: custom_search(a["query"], a.get("num", 5)),
    "google_datastore_set": lambda a: datastore_set(a["kind"], a["name"], a["data"]),
    "google_datastore_query": lambda a: datastore_query(a["kind"], a.get("limit", 10)),
    "google_status": lambda a: {
        "project": FIRESTORE_PROJECT,
        "auth": {
            "sa_token": bool(get_sa_token()),
            "oauth": bool(GOOGLE_TOKEN),
            "browser_key": bool(BROWSER_KEY),
        },
        "services": {
            "drive": True,
            "gmail": True,
            "calendar": True,
            "tasks": True,
            "search": bool(CUSTOM_SEARCH_CX),
            "datastore": True,
        },
    },
}

TOOL_SCHEMAS = {
    "google_drive_list": {"page_size": {"type": "integer"}},
    "google_drive_get": {"file_id": {"type": "string"}},
    "google_gmail_profile": {},
    "google_gmail_list": {"max_results": {"type": "integer"}},
    "google_gmail_get": {"msg_id": {"type": "string"}},
    "google_calendar_list": {},
    "google_calendar_events": {
        "calendar_id": {"type": "string"},
        "max_results": {"type": "integer"},
    },
    "google_tasks_lists": {},
    "google_tasks_list": {"tasklist_id": {"type": "string"}},
    "google_tasks_create": {
        "tasklist_id": {"type": "string"},
        "title": {"type": "string"},
        "notes": {"type": "string"},
    },
    "google_search": {"query": {"type": "string"}, "num": {"type": "integer"}},
    "google_datastore_set": {
        "kind": {"type": "string"},
        "name": {"type": "string"},
        "data": {"type": "object"},
    },
    "google_datastore_query": {
        "kind": {"type": "string"},
        "limit": {"type": "integer"},
    },
    "google_status": {},
}


def handle_request(request: dict) -> dict:
    method = request.get("method", "")
    req_id = request.get("id", 0)
    if method == "tools/list":
        tools = []
        for name, schema in TOOL_SCHEMAS.items():
            properties = {
                k: {"type": v.get("type", "string"), "description": k}
                for k, v in schema.items()
            }
            required = [k for k, v in schema.items() if v.get("required")]
            tools.append(
                {
                    "name": name,
                    "description": f"Google {name.replace('google_', '').replace('_', ' ').title()}",
                    "inputSchema": {
                        "type": "object",
                        "properties": properties,
                        "required": required,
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


def main():
    log(f"Google Cloud MCP v2 started (project: {FIRESTORE_PROJECT})")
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
