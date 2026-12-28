#!/usr/bin/env python3
"""FangBridge Codebase Map — Auto-generates CODEBASE_MAP.md. Tool: codebase_map_generate(path)."""

import json
import os
from datetime import datetime

SKIP = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "target",
    "build",
    "dist",
    ".anyRemote",
    ".cache",
    ".config",
    ".local",
    ".pki",
    ".ssh",
    ".vscode",
    "snap",
    ".dotnet",
    ".gnupg",
    "PhoneBackup",
    "PhoneMount",
}


def generate_map(root=os.path.expanduser("~")) -> dict:
    s = {
        "top_dirs": [],
        "key_files": [],
        "configs": [],
        "skills": 0,
        "agents": 0,
        "mcp_servers": 0,
        "languages": {},
        "total_files": 0,
    }
    for e in sorted(os.listdir(root)):
        if e.startswith(".") or e in SKIP:
            continue
        if os.path.isdir(os.path.join(root, e)):
            s["top_dirs"].append(e)
    ws = os.path.join(root, "workspace")
    ecc = os.path.join(ws, "ECC")
    if os.path.exists(ecc):
        a = os.path.join(ecc, "agents")
        sk = os.path.join(ecc, "skills")
        s["agents"] = (
            len([f for f in os.listdir(a) if f.endswith(".md")])
            if os.path.exists(a)
            else 0
        )
        s["skills"] = len(os.listdir(sk)) if os.path.exists(sk) else 0
    ds = os.path.join(root, ".deepseek")
    mf = os.path.join(ds, "mcp.json")
    if os.path.exists(mf):
        with open(mf) as f:
            mcp = json.load(f)
        s["mcp_servers"] = len(mcp.get("servers", {}))
    md = os.path.join(ds, "mcp-servers")
    if os.path.exists(md):
        for f in os.listdir(md):
            if f.endswith(".py"):
                s["languages"]["Python"] = s["languages"].get("Python", 0) + 1
            elif f.endswith(".sh"):
                s["languages"]["Bash"] = s["languages"].get("Bash", 0) + 1
    for f in os.listdir(ds):
        if f.endswith((".toml", ".json", ".md", ".yaml")):
            s["configs"].append(f".deepseek/{f}")
    s["total_files"] = s["agents"] + s["skills"] + s["mcp_servers"]
    s["generated"] = datetime.now().isoformat()
    return s

TOOLS = [
    (
        "codebase_map_generate",
        "Auto-generate CODEBASE_MAP.md for workspace.",
        {"root": "string"},
        None,
    ),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    return generate_map(args.get("root", os.path.expanduser("~")))


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-codebase-map", "1.0", handler, TOOLS, timeout=120)
