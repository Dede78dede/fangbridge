#!/usr/bin/env python3
"""FangBridge Hands Unified — 5 tools, 0€ via Ollama + free providers.

Fase240 hardening: niente shell (urllib per localhost, /proc/meminfo,
shutil.disk_usage, systemctl argv con nome servizio validato), eccezioni
tipizzate al posto dei bare except.
"""
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from typing import Any

OLLAMA = "http://localhost:11434/api/generate"
BASE = os.path.expanduser("~/.deepseek/mcp-servers")
_SERVICE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.@-]{0,99}$")
_NET_ERRORS = (urllib.error.URLError, OSError, ValueError, TimeoutError)


def health_pulse() -> dict[str, Any]:
    return {"ts": time.strftime("%H:%M:%S"), "ollama": _ollama_ok(),
            "hf": _hf_ok(), "engram": _engram_ok(),
            "ram_mb": _ram(), "disk_pct": _disk(), "services": _svcs()}


def _ollama_ok() -> dict[str, Any]:
    try:
        req = urllib.request.Request(
            "http://localhost:11434/api/tags",
            headers={"User-Agent": "FB/8.3"})
        with urllib.request.urlopen(req, timeout=3) as r:
            data = json.loads(r.read())
        return {"ok": True, "models": len(data.get("models", []))}
    except (*_NET_ERRORS, json.JSONDecodeError, AttributeError):
        return {"ok": False}


def _hf_ok() -> dict[str, Any]:
    try:
        req = urllib.request.Request(
            "https://huggingface.co/spaces/dede78/fangbridge-webui",
            headers={"User-Agent": "FB/8.3"})
        with urllib.request.urlopen(req, timeout=3) as r:
            return {"ok": True, "status": r.status}
    except _NET_ERRORS:
        return {"ok": False}


def _engram_ok() -> dict[str, Any]:
    try:
        req = urllib.request.Request(
            "http://localhost:7437/search?q=test&limit=1",
            headers={"User-Agent": "FB/8.3"})
        with urllib.request.urlopen(req, timeout=3) as r:
            r.read()
        return {"ok": True}
    except _NET_ERRORS:
        return {"ok": False}


def _ram() -> int:
    """MemAvailable MB da /proc/meminfo (niente free|grep|awk)."""
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    return 0


def _disk() -> int:
    try:
        usage = shutil.disk_usage("/")
        return round(usage.used * 100 / usage.total) if usage.total else 0
    except OSError:
        return 0


def _service_active(name: Any) -> bool:
    """systemctl argv; nome servizio validato (niente injection)."""
    if not isinstance(name, str) or not _SERVICE_RE.match(name):
        return False
    unit = name if name.endswith(".service") else name + ".service"
    try:
        r = subprocess.run(
            ["systemctl", "--user", "is-active", "--", unit],
            capture_output=True, text=True, timeout=5)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _svcs() -> dict[str, bool]:
    return {n: _service_active(n) for n in (
        "fangbridge-autostart", "fangbridge-tui-bridge",
        "fangbridge-websocket", "engram-http", "openfang-local")}


def hands_delegate(task: str, complexity: str = "auto") -> dict[str, Any]:
    if complexity == "auto":
        complexity = ("SIMPLE" if len(task.split()) <= 15 else
                      "MEDIUM" if len(task.split()) <= 50 else "COMPLEX")
    if complexity == "SIMPLE":
        try:
            d = json.dumps({"model": "qwen2.5:0.5b", "prompt": task,
                            "stream": False}).encode()
            req = urllib.request.Request(
                OLLAMA, data=d, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return {"provider": "ollama", "model": "qwen2.5:0.5b",
                        "text": json.loads(r.read()).get("response", ""),
                        "cost": 0}
        except (*_NET_ERRORS, json.JSONDecodeError, AttributeError):
            pass
    try:
        payload = json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
             "params": {"name": "llm_gateway_call",
                        "arguments": {"prompt": task}}})
        r = subprocess.run(
            ["python3", f"{BASE}/llm_gateway.py"], input=payload + "\n",
            capture_output=True, text=True, timeout=30)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    return json.loads(resp["result"]["content"][0]["text"])
            except (json.JSONDecodeError, KeyError, IndexError, TypeError):
                pass
    except (OSError, subprocess.TimeoutExpired):
        pass
    return {"error": "All providers failed"}


def _ollama_call(model: str, prompt: str, timeout: int = 60) -> str:
    d = json.dumps({"model": model, "prompt": prompt,
                    "stream": False}).encode()
    req = urllib.request.Request(
        OLLAMA, data=d, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read()).get("response", "")


def hands_ensemble(query: str) -> dict[str, Any]:
    steps: dict[str, Any] = {}
    t0 = time.time()
    try:
        steps["classify"] = {"model": "tinyllama",
                             "result": _ollama_call(
                                 "tinyllama:1.1b", f"Classify: {query}", 60),
                             "cost": 0}
    except (*_NET_ERRORS, json.JSONDecodeError, AttributeError):
        steps["classify"] = {"error": "failed"}
    try:
        steps["summarize"] = {"model": "gemma3:1b",
                              "result": _ollama_call(
                                  "gemma3:1b", f"Summarize: {query}", 90),
                              "cost": 0}
    except (*_NET_ERRORS, json.JSONDecodeError, AttributeError):
        steps["summarize"] = {"error": "failed"}
    return {"query": query[:200], "steps": steps,
            "elapsed_ms": round((time.time() - t0) * 1000), "cost": 0}


def hands_prefetch() -> dict[str, Any]:
    r: dict[str, Any] = {}
    hist_file = os.path.expanduser(
        "~/.deepseek/data/skill_detection_history.json")
    try:
        with open(hist_file) as f:
            history: list[Any] = json.load(f)
        freq: dict[str, int] = {}
        for entry in history:
            for skill in entry.get("activate", []):
                name = skill["name"] if isinstance(skill, dict) else skill
                freq[name] = freq.get(name, 0) + 1
        top_skills = sorted(freq.items(), key=lambda x: x[1],
                            reverse=True)[:5]
        r["predictive_skills"] = [s[0] for s in top_skills]
        r["prediction_confidence"] = f"Based on {len(history)} past detections"
    except (OSError, json.JSONDecodeError, AttributeError, KeyError, TypeError):
        r["predictive_skills"] = []

    try:
        r2 = subprocess.run(
            ["/home/linuxbrew/.linuxbrew/bin/engram", "search",
             "--query", "*", "--limit", "5", "--format", "json"],
            capture_output=True, text=True, timeout=8)
        if r2.returncode == 0:
            r["engram"] = json.loads(r2.stdout) if r2.stdout.strip() else []
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        r["engram"] = []

    det: dict[str, Any] = {}
    try:
        with open(os.path.expanduser(
                "~/.deepseek/data/skill_detection.json")) as f:
            det = json.load(f)
        r["skills"] = [s["name"] for s in det.get("activate", [])]
    except (OSError, json.JSONDecodeError, AttributeError, KeyError, TypeError):
        r["skills"] = []
    try:
        try:
            with open(hist_file) as f:
                history = json.load(f)
        except (OSError, json.JSONDecodeError):
            history = []
        history.append(det)
        if len(history) > 50:
            history = history[-50:]
        with open(hist_file, "w") as f:
            json.dump(history, f)
    except OSError:
        pass
    return {"prefetched": len(r), "data": r, "cost": 0}


def hands_status() -> dict[str, Any]:
    return {"tools": 5, "cost": "0€",
            "timer": "fangbridge-hands.timer (5min)"}


def handle(req: dict[str, Any]) -> dict[str, Any]:
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "health_pulse",
             "description": "System health: Ollama, HF, Engram, RAM, disk, services. 0€.",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "hands_delegate",
             "description": "Smart delegation Ollama→Gateway. SIMPLE=0€.",
             "inputSchema": {"type": "object",
                             "properties": {"task": {"type": "string"},
                                            "complexity": {"type": "string"}},
                             "required": ["task"]}},
            {"name": "hands_ensemble",
             "description": "3-model Ollama pipeline (classify→summarize). 0€.",
             "inputSchema": {"type": "object",
                             "properties": {"query": {"type": "string"}},
                             "required": ["query"]}},
            {"name": "hands_prefetch",
             "description": "Pre-fetch Engram+skills+rules. 0€.",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "hands_status",
             "description": "Hands system status.",
             "inputSchema": {"type": "object", "properties": {}}},
        ]}}
    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {}) or {}
        if t == "health_pulse":
            r = health_pulse()
        elif t == "hands_delegate":
            r = hands_delegate(a.get("task", ""))
        elif t == "hands_ensemble":
            r = hands_ensemble(a.get("query", ""))
        elif t == "hands_prefetch":
            r = hands_prefetch()
        elif t == "hands_status":
            r = hands_status()
        else:
            r = None
        if r:
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [
                {"type": "text", "text": json.dumps(r, indent=2)}]}}
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": "Unknown"}}


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
