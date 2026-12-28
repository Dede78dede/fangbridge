#!/usr/bin/env python3
"""FangBridge Google Workspace — Gmail + Drive + Calendar via OAuth2. MCP #119."""

import json
import os
import pickle
import sys

try:
    import fangbridge_secrets  # noqa: F401 — carica secrets.env se presente
except ImportError:
    pass

SCOPES = {
    "gmail": ["https://www.googleapis.com/auth/gmail.readonly"],
    "drive": ["https://www.googleapis.com/auth/drive.file"],
    "calendar": ["https://www.googleapis.com/auth/calendar.readonly"],
    "docs": ["https://www.googleapis.com/auth/documents.readonly"],
    "tasks": ["https://www.googleapis.com/auth/tasks"],
}
ALL_SCOPES = sum(SCOPES.values(), [])  # One auth, all services
TOKEN_FILE = os.path.expanduser("~/.deepseek/data/google_token.pickle")
CREDS_FILE = os.path.expanduser(
    "~/Downloads/client_secret_2_508404475304-io5tb5jfkuu5vtih0rmdoks4j42b3si4.apps.googleusercontent.com.json"
)


def get_service(api: str):
    """Get authenticated Google service."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow

        creds = None
        if os.path.exists(TOKEN_FILE):
            with open(TOKEN_FILE, "rb") as token:
                creds = pickle.load(token)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            elif os.path.exists(CREDS_FILE):
                flow = InstalledAppFlow.from_client_secrets_file(
                    CREDS_FILE,
                    ALL_SCOPES,  # Request ALL scopes at once
                    redirect_uri="urn:ietf:wg:oauth:2.0:oob",  # OOB flow — no localhost needed
                )
                auth_url, _ = flow.authorization_url(prompt="consent")
                print(f"\n🔗 Apri nel browser:\n{auth_url}\n", file=sys.stderr)
                print("📋 Incolla il codice: ", file=sys.stderr, end="")
                sys.stderr.flush()
                # Read from /dev/tty to avoid conflict with MCP stdin
                try:
                    with open("/dev/tty", "r") as tty:
                        code = tty.readline().strip()
                except Exception:
                    # Running non-interactively — skip OAuth, return error
                    return None, "Google OAuth requires interactive terminal (/dev/tty)"
                flow.fetch_token(code=code)
                creds = flow.credentials
            else:
                return None, "client_secret not found"

            with open(TOKEN_FILE, "wb") as token:
                pickle.dump(creds, token)

        if api in ("gmail", "drive", "calendar", "docs", "tasks"):
            from googleapiclient.discovery import build

            services = {
                "gmail": ("gmail", "v1"),
                "drive": ("drive", "v3"),
                "calendar": ("calendar", "v3"),
                "docs": ("docs", "v1"),
                "tasks": ("tasks", "v1"),
            }
            svc_name, svc_ver = services[api]
            return build(svc_name, svc_ver, credentials=creds), None
    except ImportError as e:
        return (
            None,
            "pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client",
        )
    except Exception as e:
        return None, str(e)[:200]


def gmail_recent(max_results=5):
    """Get recent emails."""
    svc, err = get_service("gmail")
    if err:
        return {"error": err}
    try:
        results = (
            svc.users().messages().list(userId="me", maxResults=max_results).execute()
        )
        messages = results.get("messages", [])
        emails = []
        for msg in messages[:max_results]:
            m = (
                svc.users()
                .messages()
                .get(
                    userId="me",
                    id=msg["id"],
                    format="metadata",
                    metadataHeaders=["From", "Subject", "Date"],
                )
                .execute()
            )
            headers = {h["name"]: h["value"] for h in m["payload"]["headers"]}
            emails.append(
                {
                    "from": headers.get("From", "?"),
                    "subject": headers.get("Subject", "?")[:100],
                    "date": headers.get("Date", "?"),
                }
            )
        return {"emails": emails, "count": len(emails)}
    except Exception as e:
        return {"error": str(e)[:200]}


def drive_list(max_results: int = 20):
    """List files from Google Drive (most recent first)."""
    svc, err = get_service("drive")
    if err:
        return {"error": err}
    try:
        results = (
            svc.files()
            .list(
                pageSize=max_results,
                fields="files(id,name,mimeType,size,modifiedTime)",
                orderBy="modifiedTime desc",
            )
            .execute()
        )
        files = [
            {
                "name": f.get("name", "?"),
                "id": f.get("id", "?"),
                "type": f.get("mimeType", "?")[:30],
                "size_mb": round(int(f.get("size", 0)) / 1048576, 1)
                if f.get("size")
                else 0,
                "modified": f.get("modifiedTime", "?")[:10],
            }
            for f in results.get("files", [])
        ]
        return {"files": files, "count": len(files)}
    except Exception as e:
        return {"error": str(e)[:200]}


def drive_backup(filepath: str, folder_id: str = "root"):
    """Backup a file to Google Drive."""
    svc, err = get_service("drive")
    if err:
        return {"error": err}
    try:
        from googleapiclient.http import MediaFileUpload

        file_metadata = {"name": os.path.basename(filepath), "parents": [folder_id]}
        media = MediaFileUpload(filepath, resumable=True)
        svc.files().create(body=file_metadata, media_body=media, fields="id").execute()
        return {"backed_up": filepath, "status": "ok"}
    except Exception as e:
        return {"error": str(e)[:200]}


def docs_read(doc_id: str):
    """Read content of a Google Doc."""
    svc, err = get_service("docs")
    if err:
        return {"error": err}
    try:
        doc = svc.documents().get(documentId=doc_id).execute()
        content = ""
        for elem in doc.get("body", {}).get("content", []):
            if "paragraph" in elem:
                for pe in elem["paragraph"]["elements"]:
                    if "textRun" in pe:
                        content += pe["textRun"]["content"]
        return {
            "doc_id": doc_id,
            "title": doc.get("title", "?"),
            "content": content[:3000],
            "chars": len(content),
        }
    except Exception as e:
        return {"error": str(e)[:200]}


def tasks_list(tasklist_id: str = "@default", max_results: int = 10):
    """List tasks from Google Tasks."""
    svc, err = get_service("tasks")
    if err:
        return {"error": err}
    try:
        tasks = svc.tasks().list(tasklist=tasklist_id, maxResults=max_results).execute()
        items = [
            {
                "title": t.get("title", "?"),
                "status": t.get("status", "?"),
                "due": t.get("due", "?"),
            }
            for t in tasks.get("items", [])
        ]
        return {"tasks": items, "count": len(items)}
    except Exception as e:
        return {"error": str(e)[:200]}


def calendar_upcoming(max_results=5):
    """Get upcoming calendar events."""
    svc, err = get_service("calendar")
    if err:
        return {"error": err}
    try:
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).isoformat()
        events = (
            svc.events()
            .list(
                calendarId="primary",
                timeMin=now,
                maxResults=max_results,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        items = [
            {
                "summary": e.get("summary", "?"),
                "start": e["start"].get("dateTime", e["start"].get("date")),
            }
            for e in events.get("items", [])
        ]
        return {"events": items, "count": len(items)}
    except Exception as e:
        return {"error": str(e)[:200]}


def handle(req):
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "gmail_recent",
                        "description": "Get recent emails from Gmail. Requires Google OAuth2 setup.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"max_results": {"type": "integer"}},
                        },
                    },
                    {
                        "name": "calendar_upcoming",
                        "description": "Get upcoming Google Calendar events.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"max_results": {"type": "integer"}},
                        },
                    },
                    {
                        "name": "drive_list",
                        "description": "List files in Google Drive (most recent first).",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"max_results": {"type": "integer"}},
                        },
                    },
                    {
                        "name": "drive_backup",
                        "description": "Backup a file to Google Drive.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"filepath": {"type": "string"}},
                            "required": ["filepath"],
                        },
                    },
                    {
                        "name": "google_auth_status",
                        "description": "Check Google OAuth2 authentication status.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "docs_read",
                        "description": "Read content of a Google Doc by ID.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"doc_id": {"type": "string"}},
                            "required": ["doc_id"],
                        },
                    },
                    {
                        "name": "tasks_list",
                        "description": "List tasks from Google Tasks.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "tasklist_id": {"type": "string"},
                                "max_results": {"type": "integer"},
                            },
                        },
                    },
                ]
            },
        }
    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "gmail_recent":
            r = gmail_recent(a.get("max_results", 5))
        elif t == "drive_list":
            r = drive_list(a.get("max_results", 20))
        elif t == "drive_backup":
            r = drive_backup(a.get("filepath", ""))
        elif t == "calendar_upcoming":
            r = calendar_upcoming(a.get("max_results", 5))
        elif t == "google_auth_status":
            r = {
                "authenticated": os.path.exists(TOKEN_FILE),
                "creds_file": os.path.exists(CREDS_FILE),
            }
        elif t == "docs_read":
            r = docs_read(a.get("doc_id", ""))
        elif t == "tasks_list":
            r = tasks_list(a.get("tasklist_id", "@default"), a.get("max_results", 10))
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {"content": [{"type": "text", "text": json.dumps(r, indent=2)}]},
        }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
