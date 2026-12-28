#!/usr/bin/env python3
"""Fase82 capabilities reali: config/stato, Ollama mai agente, no stale OFFLINE."""
import json, os, socket, sys, time, tomllib, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

def _network():
    try:
        with socket.create_connection(("1.1.1.1", 53), timeout=1):
            return True
    except OSError:
        return False

def _ollama():
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1) as r:
            models = [m["name"] for m in json.loads(r.read()).get("models", [])]
        return {"ok": True, "models": len(models), "names": models[:5],
                "agent_routing": False, "note": "tiny/on-demand, mai CodeWhale"}
    except Exception:
        return {"ok": False, "models": 0, "agent_routing": False,
                "note": "off/tiny, mai CodeWhale"}

def check_all():
    free = tomllib.loads((ROOT / "config/free-pool.toml").read_text())
    providers = [n for n, p in free.get("providers", {}).items() if p.get("free")]
    caps = {"ts": time.time(), "network": _network(), "ollama": _ollama(),
            "pay_api": True, "pay_note": "DeepSeek Pro configurato; saldo non letto",
            "free_apis": {"ok": bool(providers), "count": len(providers),
                          "providers": providers, "data_class": "public"},
            "core_lite": ["codebase-memory", "Engram", "fangbridge-contract"],
            "routing": {"public": "free prima", "internal": "Flash/Pro",
                        "secret": "locale/Pro"}}
    caps["mode"] = "CLOUD_FREE" if caps["network"] else "LOCAL"
    caps["mode_info"] = {"desc": "free public + Flash/Pro bilanciato" if caps["network"] else "solo locale",
                         "limitations": [] if caps["network"] else ["niente web/free"],
                         "suggestions": ["fang-discover route max3"]}
    out = Path(os.path.expanduser("~/.deepseek/data/capabilities.json"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(caps, indent=2, ensure_ascii=False))
    return caps

if __name__ == "__main__":
    r = check_all(); print(f"[capabilities] Mode={r['mode']} Net={r['network']} Free={r['free_apis']['count']} OllamaAgent=False")
