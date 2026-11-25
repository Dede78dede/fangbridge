#!/usr/bin/env python3
"""FangBridge Markitdown Converter — Microsoft's markitdown: any file→markdown. MCP #116."""
import json, os, sys

def convert(filepath):
    try:
        from markitdown import MarkItDown
        md = MarkItDown()
        result = md.convert(filepath)
        return {"ok": True, "file": filepath, "content": result.text_content[:5000], "chars": len(result.text_content)}
    except ImportError:
        return {"error": "pip install markitdown"}
    except Exception as e:
        return {"error": str(e)[:200]}

def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"markitdown_convert","description":"Convert any file to markdown (docx, pdf, pptx, xlsx, html, csv...). Uses Microsoft markitdown.",
             "inputSchema":{"type":"object","properties":{"filepath":{"type":"string"}},"required":["filepath"]}}
        ]}}
    if m=="tools/call" and p.get("name")=="markitdown_convert":
        r=convert(p.get("arguments",{}).get("filepath",""))
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
