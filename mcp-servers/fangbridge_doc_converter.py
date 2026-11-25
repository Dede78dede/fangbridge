#!/usr/bin/env python3
"""
FangBridge Document Converter — Normalizza documenti via pandoc.
Converte .docx, .odt, .html, .rtf → markdown pulito.
Chiamato dal pre-hook quando l'input non è testo plain.
0€, ~50 MB RAM peak (pandoc), poi libera.
"""
import subprocess, os, tempfile

SUPPORTED_INPUT = [".docx", ".odt", ".html", ".htm", ".rtf", ".rst", ".tex", ".epub", ".org"]

def convert_to_markdown(filepath: str) -> dict:
    """Convert any supported document to markdown using pandoc."""
    if not os.path.exists(filepath):
        return {"error": f"File not found: {filepath}"}
    
    ext = os.path.splitext(filepath)[1].lower()
    if ext not in SUPPORTED_INPUT:
        return {"skipped": True, "reason": f"Unsupported format: {ext}", "supported": SUPPORTED_INPUT}
    
    try:
        r = subprocess.run(["pandoc", filepath, "-t", "markdown", "--wrap=none"],
                          capture_output=True, text=True, timeout=30)
        if r.returncode == 0:
            return {"converted": True, "format_in": ext, "format_out": "markdown", 
                    "content": r.stdout[:5000], "total_chars": len(r.stdout)}
        else:
            return {"error": r.stderr[:200]}
    except FileNotFoundError:
        return {"error": "pandoc not installed. Run: sudo apt install pandoc"}
    except Exception as e:
        return {"error": str(e)[:200]}

def detect_format(filepath: str) -> dict:
    """Detect document format using 'file' command."""
    try:
        r = subprocess.run(["file", "--brief", filepath], capture_output=True, text=True, timeout=5)
        return {"filepath": filepath, "detected": r.stdout.strip()}
    except:
        return {"filepath": filepath, "detected": "unknown"}

# ═══ MCP Handler ═══
import json, sys

def handle(req: dict) -> dict:
    m = req.get("method",""); p = req.get("params",{}); rid = req.get("id",1)
    
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"doc_convert","description":"Convert document to markdown via pandoc (docx, odt, html, rtf...). Returns clean markdown text.",
             "inputSchema":{"type":"object","properties":{"filepath":{"type":"string"}},"required":["filepath"]}},
            {"name":"doc_detect","description":"Detect document format using 'file' command.",
             "inputSchema":{"type":"object","properties":{"filepath":{"type":"string"}},"required":["filepath"]}},
        ]}}
    
    if m == "tools/call":
        t = p.get("name",""); a = p.get("arguments",{})
        if t == "doc_convert":
            r = convert_to_markdown(a.get("filepath",""))
        elif t == "doc_detect":
            r = detect_format(a.get("filepath",""))
        else:
            return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
