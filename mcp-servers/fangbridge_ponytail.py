#!/usr/bin/env python3
"""Ponytail MCP — YAGNI-first code review via Ollama. MCP #121. 0€."""

import json
import subprocess


def review_diff(path="."):
    """Analyze git diff and suggest what to remove."""
    try:
        r = subprocess.run(
            ["git", "diff", "--stat", "HEAD~1"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=path,
        )
        diff = r.stdout.strip()
        if not diff:
            return {"status": "no changes to review"}

        # Count lines added/removed
        lines = diff.split("\n")
        total = len(lines)

        # Use Ollama to suggest reductions
        prompt = f"""Review this git diff. Apply YAGNI principles (You Ain't Gonna Need It).
Suggest what can be removed or simplified. Keep it concise.
Only flag real issues — don't suggest changes for the sake of it.

DIFF STAT:
{diff[:2000]}"""

        data = json.dumps(
            {
                "model": "gemma3:1b",
                "prompt": prompt,
                "stream": False,
                "options": {"num_predict": 300, "temperature": 0.2},
            }
        ).encode()
        import urllib.request

        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            review = json.loads(resp.read()).get("response", "")

        return {
            "status": "reviewed",
            "files_changed": total,
            "review": review[:500],
            "suggestions": len(review.split("\n")),
        }
    except Exception as e:
        return {"error": str(e)[:200]}

TOOLS = [
    (
        "ponytail_review",
        "Review git diff with YAGNI principles via Ollama (0€). Suggests what to remove.",
        {"path": "string"},
        None,
    ),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    return review_diff(args.get("path", "."))


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-ponytail", "1.0", handler, TOOLS, timeout=60)
