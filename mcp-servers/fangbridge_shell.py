#!/usr/bin/env python3
"""FangBridge Nano-Shell — single-tool dispatcher to rule all FangBridge services.
Usage: fang() called from system prompt. Returns compact inline status. 0 pay tokens."""

import json
import os
import subprocess
import sys
import time
import urllib.request

try:
    pass
except Exception:
    pass

# ═══ RICH — beautiful terminal output ═══
# Optional: rich terminal formatting
try:
    from rich.console import Console as _RichConsole
    from rich.table import Table as _RichTable

    _HAS_RICH = True
except Exception:
    _RichTable = None
    _RichConsole = None
    _HAS_RICH = False

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
SRC = os.path.expanduser("~/.deepseek/src")
sys.path.insert(0, SRC)


def fang(cmd: str = "/status") -> dict:
    cmd = cmd.strip().lower()
    if cmd in ("/status", "/stato", ""):
        return shell_status()
    elif cmd in ("/health", "/salute"):
        return shell_health()
    elif cmd.startswith(("/mem", "/memory")):
        return shell_memory(cmd)
    elif cmd.startswith(("/engram", "/eng")):
        return shell_engram(cmd)
    elif cmd in ("/orch", "/orchestrator", "/run"):
        return shell_orch()
    elif cmd.startswith(("/vfs", "/ls", "/cat")):
        return shell_vfs(cmd)
    elif cmd in ("/claw", "/agenti"):
        return shell_claw()
    elif cmd in ("/diag", "/limits"):
        return shell_diag()
    elif cmd in ("/free", "/save"):
        return shell_free()
    elif cmd in ("/hands", "/hand"):
        return shell_hands()
    elif cmd in ("/cost", "/tokens", "/spesa"):
        return shell_cost()
    elif cmd in ("/zero", "/free_mode", "/0eur"):
        return shell_zero(cmd)
    elif cmd in ("/webui", "/hf", "/space"):
        return shell_webui()
    elif cmd in ("/help", "/aiuto", "/?"):
        return shell_help()
    elif cmd.startswith("/models"):
        return shell_models()
    else:
        return {"error": f"Unknown: {cmd}", "try": "/help"}


def shell_status() -> dict:
    t0 = time.time()
    try:
        mcp = json.load(open(os.path.expanduser("~/.deepseek/mcp.json")))
        servers = sum(
            1
            for v in mcp.get("mcpServers", {}).values()
            if isinstance(v, dict) and v.get("enabled", True)
        )
    except Exception:
        servers = "?"
    try:
        from fangbridge.core.memory_tiers import get_tiered_memory

        stats = get_tiered_memory().stats()
    except Exception:
        stats = {}
    try:
        r = subprocess.run(
            [
                "systemctl",
                "--user",
                "list-units",
                "--type=service",
                "--no-legend",
                "fang*",
                "openfang*",
                "ollama*",
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )
        active = len([l for l in r.stdout.split("\n") if "active" in l])
    except Exception:
        active = "?"
    try:
        mem = {}
        with open("/proc/meminfo") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 2 and parts[0] in ("MemTotal:", "MemAvailable:"):
                    mem[parts[0]] = int(parts[1]) // 1024
        rm = f"{mem['MemTotal:'] - mem['MemAvailable:']}/{mem['MemTotal:']} MB"
    except Exception:
        rm = "?"
    return {
        "fangbridge": "8.2.0",
        "mcp_servers": servers,
        "systemd_active": active,
        "ram": rm,
        "memory_tiers": stats,
        "ollama_models": _ollama_models(),
        "token_saving": "~90% vs cloud-only",
        "webui": "https://huggingface.co/spaces/dede78/fangbridge-webui",
        "ms": int((time.time() - t0) * 1000),
    }


def shell_health() -> dict:
    try:
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_hands_proactive.py"],
            input=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {"name": "health_pulse", "arguments": {}},
                }
            )
            + "\n",
            capture_output=True,
            text=True,
            timeout=15,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
            except Exception:
                pass
    except Exception:
        pass
    return {"error": "health_pulse failed"}


def shell_memory(cmd: str) -> dict:
    query = cmd.replace("/mem", "").replace("/memory", "").strip() or "*"
    try:
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_memory_rules.py"],
            input=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {"name": "memory_priorities", "arguments": {}},
                }
            )
            + "\n",
            capture_output=True,
            text=True,
            timeout=10,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    data = json.loads(resp["result"]["content"][0]["text"])
                    return {
                        "query": query,
                        "rules": data.get("rules", {}).get("total", 0),
                        "memories": data.get("memories", 0),
                        "db_size_mb": data.get("db_size_mb", 0),
                    }
            except Exception:
                pass
    except Exception:
        pass

    # Fallback: read memory.md
    try:
        with open(os.path.expanduser("~/.deepseek/memory.md")) as f:
            content = f.read()
        lines = [
            l for l in content.split("\n") if query.lower() in l.lower() or query == "*"
        ]
        return {
            "query": query,
            "matches": len(lines),
            "source": "memory.md",
            "preview": lines[0][:100] if lines else "none",
        }
    except Exception:
        return {"error": "memory unavailable"}


def shell_engram(cmd: str) -> dict:
    query = cmd.replace("/engram", "").replace("/eng", "").strip() or "*"

    # Try Engram bridge MCP first (faster, non-blocking)
    try:
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_engram_bridge.py"],
            input=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "engram_search",
                        "arguments": {"query": query, "limit": 5},
                    },
                }
            )
            + "\n",
            capture_output=True,
            text=True,
            timeout=10,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    data = json.loads(resp["result"]["content"][0]["text"])
                    if isinstance(data, list):
                        return {"query": query, "entries": len(data), "data": data[:3]}
                    return {"query": query, "data": data}
            except Exception:
                pass
    except Exception:
        pass

    # Fallback: direct CLI
    try:
        r = subprocess.run(
            [
                "/home/linuxbrew/.linuxbrew/bin/engram",
                "search",
                "--query",
                query,
                "--limit",
                "5",
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        entries = json.loads(r.stdout) if r.stdout.strip() and r.returncode == 0 else []
        return {
            "query": query,
            "entries": len(entries),
            "latest": entries[0]["title"][:80] if entries else "none",
        }
    except Exception:
        return {"error": "engram unavailable"}


def shell_orch() -> dict:
    """Trigger orchestrator in background — returns immediately."""
    try:
        subprocess.Popen(
            ["python3", f"{BASE}/fangbridge_orchestrator.py", "--orchestrate"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return {
            "orchestrator": "launched",
            "mode": "background",
            "note": "Runs 6 tasks: debug+audit+fix+learn+distill+debate",
        }
    except Exception:
        return {"error": "orchestrator failed to launch"}


def shell_vfs(cmd: str) -> dict:
    parts = cmd.split(None, 1)
    sub = parts[1] if len(parts) > 1 else ""
    if sub.startswith("/mnt/"):
        try:
            data = json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "vfs_ls" if "/ls" in cmd else "vfs_cat",
                        "arguments": {"path": sub},
                    },
                }
            )
            req = urllib.request.Request(
                "http://127.0.0.1:50051/mcp",
                data=data.encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=3) as resp:
                return json.loads(
                    json.loads(resp.read())["result"]["content"][0]["text"]
                )
        except Exception:
            # Fallback: show available VFS mount points locally
            vfs_base = os.path.expanduser("~/.deepseek/data")
            mount_points = {
                "/mnt/memory": "memory.md",
                "/mnt/logs": "logs/",
                "/mnt/config": "config.toml",
                "/mnt/engram": "engram_context.json",
            }
            result = {}
            for mp, path in mount_points.items():
                full = os.path.join(vfs_base, path.replace("~/", ""))
                result[mp] = "✅ exists" if os.path.exists(full) else "❌ missing"
            return {"vfs": "offline (OpenFang :50051 not responding)", "mounts": result}
    return {"vfs": "Use: /vfs /mnt/logs/ or /vfs /mnt/config/fangbridge.yaml"}


def shell_claw() -> dict:
    return {
        "agents": [
            "picoclaw (health+edge-inference)",
            "claw-dbus (D-Bus system bridge)",
            "claw-ssh (remote SSH commands)",
            "zeroclaw (multi-channel notifications)",
        ],
        "status": "all 4 enabled, stdio-based, auto-spawned by TUI on tools/list",
        "note": "No systemd needed — MCP stdio spawns on demand.",
    }


def shell_free() -> dict:
    return {
        "ollama_models": _ollama_models(),
        "estimated_saving": "~90% vs cloud-only",
        "strategy": "≤10w→qwen2.5:0.5b, ≤50w→gemma3:1b, code→tinyllama, complex→cloud",
        "gemini_free_available": bool(os.environ.get("GEMINI_API_KEY")),
    }


def shell_hands() -> dict:
    """Hands system status via unified hands server."""
    import subprocess as sp

    try:
        r = sp.run(
            [
                "python3",
                os.path.expanduser(
                    "~/.deepseek/mcp-servers/fangbridge_hands_unified.py"
                ),
            ],
            input='{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"hands_status","arguments":{}}}\n',
            capture_output=True,
            text=True,
            timeout=5,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
            except Exception:
                pass
    except Exception:
        pass
    return {
        "tools": [
            "health_pulse",
            "hands_delegate",
            "hands_ensemble",
            "hands_prefetch",
            "hands_status",
        ],
        "note": "All 0€ via Ollama. Use fang('/hands') for status.",
    }


def shell_cost() -> dict:
    """Token cost metrics from tracker + estimates."""
    import subprocess as sp

    tracker = {}
    try:
        r = sp.run(
            [
                "python3",
                os.path.expanduser(
                    "~/.deepseek/mcp-servers/fangbridge_skill_tracker.py"
                ),
            ],
            input='{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"skill_tracker_status","arguments":{}}}\n',
            capture_output=True,
            text=True,
            timeout=5,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    tracker = json.loads(resp["result"]["content"][0]["text"])
            except Exception:
                pass
    except Exception:
        pass

    stats = tracker.get("stats", {})
    tokens_saved = stats.get("tokens_saved", 0)
    loads = stats.get("total_loads", 0)

    # Cost estimates
    saved_cost_pro = tokens_saved * 0.435 / 1_000_000  # DeepSeek V4 Pro promo
    saved_cost_flash = tokens_saved * 0.14 / 1_000_000  # V4 Flash
    saved_cost_opus = tokens_saved * 5.00 / 1_000_000  # Claude Opus

    # Estimate session tokens from log
    est_session_tokens = 0
    try:
        logdir = os.path.expanduser("~/.deepseek/logs")
        for f in os.listdir(logdir):
            if f.endswith(".log"):
                fp = os.path.join(logdir, f)
                with open(fp) as fh:
                    lines = sum(1 for _ in fh)
                est_session_tokens += lines * 3
    except Exception:
        pass

    return {
        "tokens_saved": tokens_saved,
        "skill_loads": loads,
        "est_session_tokens": est_session_tokens,
        "cost_saved": {
            "vs_deepseek_pro": f"${saved_cost_pro:.4f}",
            "vs_deepseek_flash": f"${saved_cost_flash:.4f}",
            "vs_claude_opus": f"${saved_cost_opus:.4f}",
        },
        "pricing_per_1M": {
            "deepseek_v4_pro": "$0.435 (promo) / $1.74 (standard)",
            "deepseek_v4_flash": "$0.14",
            "ollama_local": "FREE (0€)",
        },
    }


def shell_zero(cmd: str) -> dict:
    """Toggle zero-cost mode via MCP server."""
    enable = "off" not in cmd.lower()
    try:
        r = subprocess.run(
            ["python3", f"{BASE}/fangbridge_zero_cost.py"],
            input=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "zero_cost_toggle",
                        "arguments": {"enable": enable},
                    },
                }
            )
            + "\n",
            capture_output=True,
            text=True,
            timeout=5,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
            except Exception:
                pass
    except Exception:
        pass
    return {"error": "zero_cost toggle failed"}


def shell_webui() -> dict:
    return {
        "hf_space": "https://huggingface.co/spaces/dede78/fangbridge-webui",
        "description": "FangBridge WebUI — 276 skill ECC, detector v2.0, dashboard pubblica",
        "note": "Demo interattiva con skill detection. Apri nel browser.",
        "url": "https://huggingface.co/spaces/dede78/fangbridge-webui",
    }


def shell_diag() -> dict:
    """Diagnostics: effective memory limits (swap + virt)."""
    try:
        import psutil

        vmem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "ram_total_mb": vmem.total // 1024**2,
            "ram_available_mb": vmem.available // 1024**2,
            "ram_used_pct": vmem.percent,
            "swap_total_mb": swap.total // 1024**2,
            "swap_used_mb": swap.used // 1024**2,
            "swap_free_mb": swap.free // 1024**2,
            "effective_mb": (vmem.total + swap.total) // 1024**2,
            "note": "Virtual = RAM + Swap. Overcommit allows > physical.",
        }
    except Exception:
        try:
            with open("/proc/meminfo") as f:
                mem = {}
                for line in f:
                    if ":" in line:
                        k, v = line.split(":", 1)
                        mem[k.strip()] = int(v.strip().split()[0])
            return {
                "ram_total_mb": mem.get("MemTotal", 0) // 1024,
                "ram_available_mb": mem.get("MemAvailable", 0) // 1024,
                "swap_total_mb": mem.get("SwapTotal", 0) // 1024,
                "swap_free_mb": mem.get("SwapFree", 0) // 1024,
                "effective_mb": (mem.get("MemTotal", 0) + mem.get("SwapTotal", 0))
                // 1024,
            }
        except Exception:
            return {"error": "Cannot read memory info"}


def shell_help() -> dict:
    return {
        "commands": [
            "/status — dashboard",
            "/health — health pulse",
            "/mem [q] — search memory",
            "/webui — HF Space WebUI",
            "/cost — token metrics & savings",
            "/engram [q] — search Engram",
            "/orch — trigger orchestrator",
            "/vfs /mnt/logs/ — explore VFS",
            "/claw — Claw agents",
            "/free — token savings",
            "/models — Ollama models",
        ]
    }


def shell_models() -> dict:
    return {"models": _ollama_models()}


def _ollama_models() -> list:
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=3) as r:
            return [m["name"] for m in json.loads(r.read()).get("models", [])]
    except Exception:
        return ["ollama offline"]


# ─── MCP Interface ───────────────────────────────────────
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
                        "name": "fang",
                        "description": "FangBridge universal dispatcher. Commands: /status /health /webui /mem /engram /orch /vfs /claw /free /models /help. 0 pay tokens, sub-second response.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "command": {
                                    "type": "string",
                                    "description": "Command with optional args, e.g. /status or /mem error",
                                }
                            },
                            "required": ["command"],
                        },
                    },
                ]
            },
        }
    if method == "tools/call" and params.get("name") == "fang":
        result = fang(params.get("arguments", {}).get("command", "/status"))
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "content": [{"type": "text", "text": json.dumps(result, indent=2)}]
            },
        }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
