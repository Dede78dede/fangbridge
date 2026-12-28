#!/usr/bin/env python3
"""
FangBridge Document Converter — Normalizza documenti via pandoc.
Converte .docx, .odt, .html, .rtf → markdown pulito.
Chiamato dal pre-hook quando l'input non è testo plain.
0€, ~50 MB RAM peak (pandoc), poi libera.
"""

import os
import subprocess

SUPPORTED_INPUT = [
    ".docx",
    ".odt",
    ".html",
    ".htm",
    ".rtf",
    ".rst",
    ".tex",
    ".epub",
    ".org",
]


def convert_to_markdown(filepath: str) -> dict:
    """Convert any supported document to markdown using pandoc."""
    if not os.path.exists(filepath):
        return {"error": f"File not found: {filepath}"}

    ext = os.path.splitext(filepath)[1].lower()
    if ext not in SUPPORTED_INPUT:
        return {
            "skipped": True,
            "reason": f"Unsupported format: {ext}",
            "supported": SUPPORTED_INPUT,
        }

    try:
        r = subprocess.run(
            ["pandoc", filepath, "-t", "markdown", "--wrap=none"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if r.returncode == 0:
            return {
                "converted": True,
                "format_in": ext,
                "format_out": "markdown",
                "content": r.stdout[:5000],
                "total_chars": len(r.stdout),
            }
        else:
            return {"error": r.stderr[:200]}
    except FileNotFoundError:
        return {"error": "pandoc not installed. Run: sudo apt install pandoc"}
    except Exception as e:
        return {"error": str(e)[:200]}


def detect_format(filepath: str) -> dict:
    """Detect document format using 'file' command."""
    try:
        r = subprocess.run(
            ["file", "--brief", filepath], capture_output=True, text=True, timeout=5
        )
        return {"filepath": filepath, "detected": r.stdout.strip()}
    except Exception:
        return {"filepath": filepath, "detected": "unknown"}


TOOLS = [
    (
        "doc_convert",
        "Convert document to markdown via pandoc (docx, odt, html, rtf...). Returns clean markdown text.",
        {"filepath": "string"},
    ),
    (
        "doc_detect",
        "Detect document format using 'file' command.",
        {"filepath": "string"},
    ),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    if name == "doc_convert":
        return convert_to_markdown(args.get("filepath", ""))
    return detect_format(args.get("filepath", ""))


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-doc-converter", "1.0", handler, TOOLS, timeout=120)
