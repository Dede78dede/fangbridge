#!/usr/bin/env python3
"""
FangBridge Auto-Discovery — Scan, test, and register new MCP servers.
Finds .py files not yet in mcp.json, validates them, auto-registers.
"""

import json
import os
import subprocess

MCP_DIR = os.path.expanduser("~/.deepseek/mcp-servers")
MCP_JSON = os.path.expanduser("~/.deepseek/mcp.json")
REGISTRY = os.path.expanduser("~/.deepseek/data/meta_registry.json")

# ═══ CORE FUNCTIONS ═══


def _load_mcp_config() -> dict:
    with open(MCP_JSON) as f:
        return json.load(f)


def _save_mcp_config(cfg: dict):
    with open(MCP_JSON, "w") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def _test_server(filepath: str, timeout: int = 5) -> dict:
    """Test if a .py file is a valid MCP server. Returns {valid, tools, error}."""
    if not filepath.endswith(".py"):
        return {"valid": False, "error": "Not a Python file"}

    payload = '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}\n'
    try:
        r = subprocess.run(
            ["python3", filepath],
            input=payload + "\n",
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp and "tools" in resp["result"]:
                    tools = resp["result"]["tools"]
                    return {
                        "valid": True,
                        "tools_count": len(tools),
                        "tools": [t["name"] for t in tools[:10]],
                        "filepath": filepath,
                    }
            except Exception:
                pass
        return {
            "valid": False,
            "error": "No valid MCP response",
            "stderr": r.stderr[:200],
        }
    except subprocess.TimeoutExpired:
        return {"valid": False, "error": f"Timeout ({timeout}s)"}
    except Exception as e:
        return {"valid": False, "error": str(e)[:200]}


def _rebuild_registry():
    """Rebuild Meta-Router registry from all registered servers."""
    cfg = _load_mcp_config()
    registry = {}

    for name in sorted(cfg["servers"].keys()):
        if name == "timeouts":
            continue
        srv = cfg["servers"][name]
        args = srv.get("args", [])
        if len(args) < 2:
            continue
        fpath = args[1]
        if not os.path.exists(fpath):
            continue

        payload = '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}\n'
        try:
            r = subprocess.run(
                ["python3", fpath],
                input=payload + "\n",
                capture_output=True,
                text=True,
                timeout=3,
            )
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp and "tools" in resp["result"]:
                        tools = resp["result"]["tools"]
                        registry[name] = {
                            "path": fpath,
                            "tools": {
                                t["name"]: t.get("description", "")[:150] for t in tools
                            },
                        }
                except Exception:
                    pass
        except Exception:
            pass

    os.makedirs(os.path.dirname(REGISTRY), exist_ok=True)
    with open(REGISTRY, "w") as f:
        json.dump(registry, f, indent=2)

    return len(registry)


# ═══ DISCOVERY TOOLS ═══


def discovery_scan(path: str = None) -> dict:
    """Scan for .py files not registered in mcp.json. Auto-test each."""
    scan_dir = path or MCP_DIR
    if not os.path.isdir(scan_dir):
        return {"error": f"Not a directory: {scan_dir}"}

    cfg = _load_mcp_config()
    registered_paths = set()

    for name, srv in cfg["servers"].items():
        args = srv.get("args", [])
        if len(args) >= 2:
            registered_paths.add(os.path.abspath(args[1]))

    # Find .py files not registered
    candidates = []
    for fname in sorted(os.listdir(scan_dir)):
        if not fname.endswith(".py"):
            continue
        fpath = os.path.abspath(os.path.join(scan_dir, fname))
        if fpath not in registered_paths and "__pycache__" not in fpath:
            candidates.append(fpath)

    # Quick test: only first 10 candidates (full scan on register_all)
    results = []
    valid_count = 0
    broken_count = 0

    for fpath in candidates[:10]:  # Limit to 10 for speed
        test = _test_server(fpath, timeout=2)
        results.append(
            {
                "file": os.path.basename(fpath),
                "path": fpath,
                "valid": test["valid"],
                "tools": test.get("tools_count", 0) if test["valid"] else 0,
                "error": test.get("error") if not test["valid"] else None,
            }
        )
        if test["valid"]:
            valid_count += 1
        else:
            broken_count += 1

    return {
        "scan_dir": scan_dir,
        "total_py_files": sum(1 for f in os.listdir(scan_dir) if f.endswith(".py")),
        "registered": len(registered_paths),
        "candidates": len(candidates),
        "valid_new": valid_count,
        "broken": broken_count,
        "results": results,
    }


def discovery_test(server_path: str) -> dict:
    """Test a single server file."""
    fpath = (
        os.path.expanduser(server_path) if server_path.startswith("~") else server_path
    )
    if not os.path.exists(fpath):
        # Try in MCP directory
        fpath = os.path.join(
            MCP_DIR,
            server_path
            if not server_path.startswith("/")
            else os.path.basename(server_path),
        )
    if not os.path.exists(fpath):
        return {"error": f"File not found: {fpath}"}

    return _test_server(fpath, timeout=10)


def discovery_register(
    server_path: str, name: str = None, auto_enable: bool = False
) -> dict:
    """Register a discovered server in mcp.json."""
    fpath = (
        os.path.expanduser(server_path) if server_path.startswith("~") else server_path
    )
    if not os.path.exists(fpath):
        fpath = os.path.join(MCP_DIR, os.path.basename(server_path))
    if not os.path.exists(fpath):
        return {"error": f"File not found: {fpath}"}

    # Test first
    test = _test_server(fpath, timeout=5)
    if not test["valid"]:
        return {"error": f"Server validation failed: {test.get('error', 'unknown')}"}

    # Generate server name
    if not name:
        name = os.path.basename(fpath).replace(".py", "")

    cfg = _load_mcp_config()

    if name in cfg["servers"]:
        return {"error": f"Server '{name}' already registered"}

    cfg["servers"][name] = {
        "command": "python3",
        "args": ["python3", fpath],
        "env": {},
        "url": None,
        "disabled": not auto_enable,
        "enabled": auto_enable,
        "_note": f"Auto-discovered ({test['tools_count']} tools). Tested OK.",
    }

    _save_mcp_config(cfg)

    # Rebuild registry
    reg_count = _rebuild_registry()

    return {
        "registered": name,
        "path": fpath,
        "tools": test["tools_count"],
        "tool_names": test.get("tools", [])[:10],
        "enabled": auto_enable,
        "registry_servers": reg_count,
    }


def discovery_register_all() -> dict:
    """Scan and auto-register all valid new servers."""
    scan = discovery_scan()

    registered = []
    skipped = []

    for result in scan.get("results", []):
        if result["valid"]:
            reg = discovery_register(result["path"], auto_enable=False)
            if "error" not in reg:
                registered.append(reg["registered"])
            else:
                skipped.append({"file": result["file"], "error": reg["error"]})

    return {
        "scanned": scan.get("candidates", 0),
        "registered": registered,
        "registered_count": len(registered),
        "skipped": skipped,
        "registry_total": _rebuild_registry(),
    }


# ═══ MCP HANDLER ═══

TOOLS = [
    (
        "discovery_scan",
        "Scan directory for unregistered .py MCP servers. Auto-tests each candidate.",
        {"path": "str"},
    ),
    (
        "discovery_test",
        "Test a single .py file: is it a valid MCP server?",
        {"server_path": "str"},
    ),
    (
        "discovery_register",
        "Register a tested server in mcp.json + rebuild registry.",
        {"server_path": "str", "name": "str", "auto_enable": "bool"},
    ),
    (
        "discovery_register_all",
        "Scan, test, and register ALL new valid servers at once.",
        {},
    ),
    (
        "discovery_rebuild",
        "Rebuild Meta-Router registry from all registered servers.",
        {},
    ),
]


def handle(req: dict) -> dict:
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)

    if m == "tools/list":
        tools_out = []
        for name, desc, params in TOOLS:
            props = {}
            reqd = []
            for pname, ptype in params.items():
                props[pname] = {"type": ptype, "description": pname.replace("_", " ")}
                reqd.append(pname)
            schema = {"type": "object", "properties": props}
            if reqd:
                schema["required"] = reqd
            tools_out.append({"name": name, "description": desc, "inputSchema": schema})
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": tools_out}}

    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})
        try:
            if t == "discovery_scan":
                r = discovery_scan(a.get("path"))
            elif t == "discovery_test":
                r = discovery_test(a.get("server_path", ""))
            elif t == "discovery_register":
                r = discovery_register(
                    a.get("server_path", ""), a.get("name"), a.get("auto_enable", False)
                )
            elif t == "discovery_register_all":
                r = discovery_register_all()
            elif t == "discovery_rebuild":
                r = {"rebuilt": _rebuild_registry()}
            else:
                return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(r, ensure_ascii=False, default=str),
                        }
                    ]
                },
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps({"error": str(e)[:200]})}
                    ]
                },
            }

    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
