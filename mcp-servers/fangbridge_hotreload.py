# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Plugin Hot-Reload — Reload MCP servers without restarting TUI.
Inspired by Jarvis PluginHotReload: drain→save→unload→load→restore."""

import json
import os
import py_compile
import subprocess
import sys
import time

BASE = os.path.expanduser("~/.deepseek/mcp-servers")


def reload_server(server_name):
    """Hot-reload a single MCP server: syntax check → restart."""
    server_file = os.path.join(BASE, server_name + ".py")
    if not os.path.exists(server_file):
        server_file = os.path.join(BASE, "fangbridge_" + server_name + ".py")
    if not os.path.exists(server_file):
        return {"error": f"Server not found: {server_name}"}

    # Step 1: Syntax check
    try:
        py_compile.compile(server_file, doraise=True)
    except py_compile.PyCompileError as e:
        return {"error": f"Syntax error: {e}", "reloaded": False}

    # Step 2: Drain (kill existing process if running)
    try:
        subprocess.run(
            ["pkill", "-f", os.path.basename(server_file)],
            capture_output=True,
            timeout=5,
        )
    except Exception:
        pass

    # Step 3: Verify it starts
    try:
        req = json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        )
        r = subprocess.run(
            ["python3", server_file],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=10,
        )
        if '"result"' in r.stdout:
            tools = r.stdout.count('"name"')
            return {
                "reloaded": True,
                "server": server_name,
                "tools": tools,
                "verified": True,
            }
        else:
            return {
                "reloaded": False,
                "error": "Server starts but doesn't respond",
                "stderr": r.stderr[:200],
            }
    except Exception as e:
        return {"reloaded": False, "error": str(e)}


def reload_all():
    """Hot-reload all MCP servers."""
    results = []
    for f in sorted(os.listdir(BASE)):
        if f.startswith("fangbridge_") and f.endswith(".py") and "tui_" not in f:
            name = f.replace(".py", "")
            r = reload_server(name)
            results.append(r)
            time.sleep(0.1)  # Avoid thundering herd

    ok = sum(1 for r in results if r.get("reloaded"))
    return {
        "total": len(results),
        "ok": ok,
        "failed": len(results) - ok,
        "results": results[:10],
    }


def list_servers():
    """List all MCP servers with their tool count."""
    servers = []
    for f in sorted(os.listdir(BASE)):
        if f.startswith("fangbridge_") and f.endswith(".py"):
            name = f.replace(".py", "")
            filepath = os.path.join(BASE, f)
            try:
                with open(filepath) as fh:
                    lines = len(fh.readlines())
                try:
                    py_compile.compile(filepath, doraise=True)
                    syntax = "OK"
                except Exception:
                    syntax = "ERROR"
                servers.append({"name": name, "lines": lines, "syntax": syntax})
            except Exception:
                pass
    return servers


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
                        "name": "hotreload_server",
                        "description": "Hot-reload a single MCP server",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"server": {"type": "string"}},
                            "required": ["server"],
                        },
                    },
                    {
                        "name": "hotreload_all",
                        "description": "Hot-reload all MCP servers",
                        "inputSchema": {"type": "object"},
                    },
                    {
                        "name": "hotreload_list",
                        "description": "List all servers with syntax status",
                        "inputSchema": {"type": "object"},
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "hotreload_server":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(reload_server(a["server"]))}
                    ]
                },
            }
        elif t == "hotreload_all":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(reload_all())}]
                },
            }
        elif t == "hotreload_list":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(list_servers())}]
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
