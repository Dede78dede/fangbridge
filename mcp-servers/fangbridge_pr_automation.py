# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge PR Automation - Create PRs, review, auto-fix, merge gate."""

import json
import os
import subprocess
import sys

from fangbridge_rate_limiter import rate_check

REPO = "example-owner/fangbridge"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
CWD = os.path.expanduser("~/.deepseek")


def gh(*args):
    env = {**os.environ, "GITHUB_TOKEN": TOKEN} if TOKEN else os.environ
    r = subprocess.run(
        ["gh"] + list(args),
        capture_output=True,
        text=True,
        timeout=30,
        cwd=CWD,
        env=env,
    )
    return {
        "ok": r.returncode == 0,
        "stdout": r.stdout[:2000],
        "stderr": r.stderr[:500],
    }


def create_pr(title, body, base="master"):
    r = subprocess.run(
        ["git", "branch", "--show-current"], capture_output=True, text=True, cwd=CWD
    )
    head = r.stdout.strip()
    return gh(
        "pr", "create", "--title", title, "--body", body, "--base", base, "--head", head
    )


def list_prs(state="open", limit=5):
    r = subprocess.run(
        [
            "gh",
            "pr",
            "list",
            "--state",
            state,
            "--limit",
            str(limit),
            "--json",
            "number,title,state,createdAt",
        ],
        capture_output=True,
        text=True,
        cwd=CWD,
        env={**os.environ, "GITHUB_TOKEN": TOKEN},
    )
    try:
        return {"prs": json.loads(r.stdout)}
    except Exception:
        return {"error": r.stdout[:200]}


def post_review(pr_number, comment, approve=False):
    if approve:
        return gh("pr", "review", str(pr_number), "--approve", "--body", comment)
    return gh("pr", "comment", str(pr_number), "--body", comment)


def auto_fix(description):
    subprocess.run(["git", "add", "-A"], capture_output=True, cwd=CWD)
    r = subprocess.run(
        ["git", "commit", "-m", f"Auto-fix: {description}"],
        capture_output=True,
        text=True,
        cwd=CWD,
    )
    if r.returncode == 0:
        return gh("push")
    return {"ok": False, "error": "Nothing to commit"}


def merge_pr(pr_number, method="merge"):
    return gh("pr", "merge", str(pr_number), f"--{method}")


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
                        "name": "pr_create",
                        "description": "Create a GitHub PR",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "body": {"type": "string"},
                            },
                            "required": ["title", "body"],
                        },
                    },
                    {
                        "name": "pr_list",
                        "description": "List open PRs",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "pr_review",
                        "description": "Post review comment",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "pr_number": {"type": "integer"},
                                "comment": {"type": "string"},
                            },
                            "required": ["pr_number", "comment"],
                        },
                    },
                    {
                        "name": "pr_auto_fix",
                        "description": "Commit and push fix",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"description": {"type": "string"}},
                            "required": ["description"],
                        },
                    },
                    {
                        "name": "pr_merge",
                        "description": "Merge a PR",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"pr_number": {"type": "integer"}},
                            "required": ["pr_number"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "pr_create":
            r = create_pr(a["title"], a["body"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "pr_list":
            r = list_prs()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "pr_review":
            r = post_review(a["pr_number"], a["comment"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "pr_auto_fix":
            r = auto_fix(a["description"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "pr_merge":
            r = merge_pr(a["pr_number"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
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
