# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge MCP Generator - Create MCP servers from specs/templates."""

import json
import os
import py_compile
import tempfile

from fangbridge_rate_limiter import rate_check


def generate(name, description, tools):
    """Generate MCP server from tool list."""
    tool_lines = []
    handler_lines = []
    for tool in tools:
        tname = tool["name"]
        tdesc = tool.get("description", "")
        params = tool.get("parameters", {})
        schema = json.dumps({"type": "object", "properties": params})
        tool_lines.append(
            f'            {{"name":"{tname}","description":"{tdesc}","inputSchema":{schema}}}'
        )
        handler_kind = "if" if not handler_lines else "elif"
        handler_lines.append(
            f'        {handler_kind} t == "{tname}": return {{"jsonrpc":"2.0","id":rid,"result":{{"content":[{{"type":"text","text":json.dumps({{"ok":True}})}}]}}}}'
        )

    tools_str = ",\n".join(tool_lines)
    handlers_str = "\n".join(handler_lines)

    code = f'''#!/usr/bin/env python3
"""{description}"""
import json, sys

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if not rate_check(req.get("client_ip","127.0.0.1")):
        return {{"jsonrpc":"2.0","id":rid,"error":{{"code":429,"message":"Too Many Requests"}}}}
    if m == "tools/list":
        return {{"jsonrpc":"2.0","id":rid,"result":{{"tools":[
{tools_str}
        ]}}}}
    elif m == "tools/call":
        p = req.get("params",{{}}); t = p.get("name",""); a = p.get("arguments",{{}})
{handlers_str}
    return {{"jsonrpc":"2.0","id":rid,"error":{{"code":-32601,"message":"Not found"}}}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
'''
    return code


def scaffold(name):
    """Scaffold minimal MCP server."""
    code = f'''#!/usr/bin/env python3
"""{name} - MCP Server"""
import json, sys, time

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if not rate_check(req.get("client_ip","127.0.0.1")):
        return {{"jsonrpc":"2.0","id":rid,"error":{{"code":429,"message":"Too Many Requests"}}}}
    if m == "tools/list":
        return {{"jsonrpc":"2.0","id":rid,"result":{{"tools":[
            {{"name":"{name}_ping","description":"Health check","inputSchema":{{"type":"object"}}}},
            {{"name":"{name}_status","description":"Status","inputSchema":{{"type":"object"}}}},
        ]}}}}
    elif m == "tools/call":
        p = req.get("params",{{}}); t = p.get("name","")
        if t == "{name}_ping": return {{"jsonrpc":"2.0","id":rid,"result":{{"content":[{{"type":"text","text":json.dumps({{"pong":True,"ts":time.time()}})}}]}}}}
        elif t == "{name}_status": return {{"jsonrpc":"2.0","id":rid,"result":{{"content":[{{"type":"text","text":json.dumps({{"name":"{name}","ready":True}})}}]}}}}
    return {{"jsonrpc":"2.0","id":rid,"error":{{"code":-32601,"message":"Not found"}}}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
'''
    return code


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
                        "name": "mcp_generate",
                        "description": "Generate MCP server from tool spec",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "description": {"type": "string"},
                                "tools": {"type": "array"},
                            },
                            "required": ["name", "description", "tools"],
                        },
                    },
                    {
                        "name": "mcp_scaffold",
                        "description": "Scaffold minimal MCP server",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"name": {"type": "string"}},
                            "required": ["name"],
                        },
                    },
                    {
                        "name": "mcp_validate",
                        "description": "Validate MCP server syntax",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"code": {"type": "string"}},
                            "required": ["code"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "mcp_generate":
            code = generate(a["name"], a.get("description", ""), a.get("tools", []))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"code": code})}]
                },
            }
        elif t == "mcp_scaffold":
            code = scaffold(a["name"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"code": code})}]
                },
            }
        elif t == "mcp_validate":
            with tempfile.NamedTemporaryFile(suffix=".py", delete=False) as f:
                f.write(a["code"].encode())
                f.flush()
                try:
                    py_compile.compile(f.name, doraise=True)
                    os.unlink(f.name)
                except py_compile.PyCompileError as e:
                    os.unlink(f.name)
                    return {
                        "jsonrpc": "2.0",
                        "id": rid,
                        "result": {
                            "content": [
                                {
                                    "type": "text",
                                    "text": json.dumps(
                                        {"valid": False, "error": str(e)}
                                    ),
                                }
                            ]
                        },
                    }
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"valid": True})}]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
