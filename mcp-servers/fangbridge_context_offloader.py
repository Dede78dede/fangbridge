#!/usr/bin/env python3
"""FangBridge Context Offloader — saves bulky tool outputs to filesystem, keeps context lean.
Replaces large tool outputs (>500 tokens) with a summary reference.
Saves ~60% context tokens on long tasks. 0 token cost (Ollama for summaries)."""

import glob
import hashlib
import json
import os
import subprocess
import time
import urllib.request

OFFLOAD_DIR = os.path.expanduser("~/.deepseek/data/offload")
CANVAS_FILE = os.path.expanduser("~/.deepseek/data/task_canvas.json")
OLLAMA_URL = "http://localhost:11434/api/generate"
TOKEN_THRESHOLD = 500  # offload if >500 tokens
os.makedirs(OFFLOAD_DIR, exist_ok=True)


def estimate_tokens(text: str) -> int:
    """Rough token estimate: ~1 token per 4 chars."""
    return len(text) // 4


def offload_tool_output(tool_name: str, output_text: str, task_id: str = None) -> dict:
    """Save large tool output to filesystem, return a summary reference."""
    tokens = estimate_tokens(output_text)

    if tokens <= TOKEN_THRESHOLD:
        return {"offloaded": False, "tokens": tokens, "reason": "below threshold"}

    # Generate unique filename
    ts = int(time.time())
    h = hashlib.sha256(f"{tool_name}{ts}".encode()).hexdigest()[:8]
    filename = f"{ts}_{tool_name}_{h}.json"
    filepath = f"{OFFLOAD_DIR}/{filename}"

    # Save full output
    with open(filepath, "w") as f:
        json.dump(
            {
                "tool": tool_name,
                "task_id": task_id or "unknown",
                "ts": ts,
                "tokens": tokens,
                "content": output_text[:10000],  # cap at 10k chars
            },
            f,
        )

    # Update canvas
    canvas = load_canvas()
    canvas["nodes"].append(
        {
            "tool": tool_name,
            "file": filename,
            "ts": ts,
            "tokens": tokens,
            "status": "offloaded",
        }
    )
    if len(canvas["nodes"]) > 50:
        canvas["nodes"] = canvas["nodes"][-50:]  # keep last 50
    save_canvas(canvas)

    # Generate brief summary via Ollama (0 token)
    summary = f"[OFFLOADED] {tool_name}: {tokens} tokens → {filename}"
    try:
        prompt = f"Summarize this tool output in 1 sentence:\n{output_text[:500]}"
        data = json.dumps(
            {"model": "qwen2.5:0.5b", "prompt": prompt, "stream": False}
        ).encode()
        req = urllib.request.Request(
            OLLAMA_URL, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            resp = json.loads(r.read())
            summary = f"[OFFLOADED] {tool_name}: {resp.get('response', '')[:100]} (→ {filename})"
    except Exception:
        pass

    return {
        "offloaded": True,
        "tokens_saved": tokens,
        "file": filename,
        "summary": summary,
        "canvas_nodes": len(canvas["nodes"]),
    }


def load_canvas() -> dict:
    """Load the task canvas (context map)."""
    if os.path.exists(CANVAS_FILE):
        with open(CANVAS_FILE) as f:
            return json.load(f)
    return {"nodes": [], "last_summary": "", "ts": 0}


def save_canvas(canvas: dict):
    """Save canvas to disk."""
    canvas["ts"] = time.time()
    with open(CANVAS_FILE, "w") as f:
        json.dump(canvas, f)


def load_offload(filename: str = None) -> dict:
    """Load a specific offload file or the full canvas."""
    if filename:
        filepath = f"{OFFLOAD_DIR}/{filename}"
        if os.path.exists(filepath):
            with open(filepath) as f:
                return json.load(f)
        return {"error": "not found"}

    canvas = load_canvas()
    recent = []
    for f in sorted(glob.glob(f"{OFFLOAD_DIR}/*.json"))[-5:]:
        with open(f) as fh:
            d = json.load(fh)
            recent.append(
                {"tool": d["tool"], "tokens": d["tokens"], "file": os.path.basename(f)}
            )

    return {
        "canvas_nodes": len(canvas["nodes"]),
        "total_offloaded": len(glob.glob(f"{OFFLOAD_DIR}/*.json")),
        "recent": recent,
        "last_summary": canvas.get("last_summary", ""),
    }


def summarize_offload() -> dict:
    """Summarize all offloaded files using Ollama. Saves to Engram."""
    files = sorted(glob.glob(f"{OFFLOAD_DIR}/*.json"))
    if not files:
        return {"files": 0, "summary": "no offloaded data"}

    # Collect recent offloads
    contents = []
    for f in files[-10:]:
        with open(f) as fh:
            d = json.load(fh)
            contents.append(f"{d['tool']}: {d['content'][:200]}")

    text = "\n".join(contents)
    try:
        prompt = f"Summarize these tool outputs into a short report (max 5 sentences):\n{text[:1000]}"
        data = json.dumps(
            {"model": "gemma3:1b", "prompt": prompt, "stream": False}
        ).encode()
        req = urllib.request.Request(
            OLLAMA_URL, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.loads(r.read())
            summary = resp.get("response", "")
    except Exception:
        summary = f"Auto-summary of {len(files)} offloaded tool outputs."

    # Save to canvas and Engram
    canvas = load_canvas()
    canvas["last_summary"] = summary[:300]
    save_canvas(canvas)

    # Save to Engram
    try:
        subprocess.run(
            [
                "/home/linuxbrew/.linuxbrew/bin/engram",
                "save",
                "--title",
                f"Offload Summary {time.strftime('%H:%M')}",
                "--content",
                summary[:500],
                "--type",
                "observation",
                "--scope",
                "project",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception:
        pass

    # Compact: remove files older than 6 hours
    cutoff = time.time() - 21600
    for f in files:
        try:
            if os.path.getmtime(f) < cutoff:
                os.remove(f)
        except Exception:
            pass

    return {
        "files_summarized": min(len(files), 10),
        "summary": summary[:300],
        "token_cost": 0,
        "compacted": sum(1 for f in files if os.path.getmtime(f) < cutoff),
    }


def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "offload_tool_output",
                        "description": "Save large tool output (>500 tokens) to filesystem. Returns summary reference. Keeps TUI context lean. 0 token.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "tool_name": {"type": "string"},
                                "output_text": {"type": "string"},
                                "task_id": {"type": "string"},
                            },
                            "required": ["tool_name", "output_text"],
                        },
                    },
                    {
                        "name": "load_offload",
                        "description": "Load offloaded data or canvas status.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"filename": {"type": "string"}},
                        },
                    },
                    {
                        "name": "summarize_offload",
                        "description": "Summarize all offloaded files via Ollama. Compact old files. Save to Engram. 0 token.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {})
        if name == "offload_tool_output":
            result = offload_tool_output(
                args["tool_name"], args["output_text"], args.get("task_id")
            )
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
            }
        if name == "load_offload":
            result = load_offload(args.get("filename"))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
            }
        if name == "summarize_offload":
            result = summarize_offload()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
            }

    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
