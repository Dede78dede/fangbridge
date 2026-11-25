#!/usr/bin/env python3
"""
FangBridge Capabilities Checker — Verifica cosa è disponibile a costo 0.
Nessuna API call, nessun token. Funziona anche offline.
Output: ~/.deepseek/data/capabilities.json
"""
import json, os, subprocess, time

CAPABILITIES_FILE = os.path.expanduser("~/.deepseek/data/capabilities.json")

def check_network(timeout=2) -> bool:
    """Ping test — 0€, funziona offline."""
    try:
        r = subprocess.run(["ping","-c","1","-W",str(timeout),"1.1.1.1"],
                          capture_output=True, timeout=timeout+2)
        return r.returncode == 0
    except: return False

def check_ollama(timeout=3) -> dict:
    """Check Ollama locale — 0€."""
    try:
        import urllib.request
        req = urllib.request.Request("http://localhost:11434/api/tags")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
            models = [m["name"] for m in data.get("models",[])]
            return {"ok": True, "models": len(models), "names": models[:5]}
    except: return {"ok": False, "models": 0}

def check_pay_api() -> bool:
    """Check if DeepSeek pay API is configured — 0€ (solo file I/O)."""
    try:
        config = os.path.expanduser("~/.deepseek/config.toml")
        with open(config) as f:
            for line in f:
                if "api_key" in line and "sk-" in line:
                    return True
        return False
    except: return False

def check_free_apis() -> dict:
    """Check free provider availability — 0€ (solo file I/O)."""
    try:
        usage = os.path.expanduser("~/.deepseek/data/gateway_usage.json")
        if os.path.exists(usage):
            with open(usage) as f:
                data = json.load(f)
            available = {k: v for k, v in data.get("daily", {}).items() if v > 0}
            return {"ok": len(available) > 0, "count": len(available), "providers": list(available.keys())[:5]}
    except: pass
    return {"ok": False, "count": 0}

def check_proxy(timeout=2) -> bool:
    """Check if gateway proxy is running — 0€."""
    try:
        import urllib.request
        req = urllib.request.Request("http://localhost:8081/")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except: return False

def compute_mode(caps: dict) -> str:
    """Compute operational mode from capabilities."""
    net = caps.get("network", False)
    oll = caps.get("ollama", {}).get("ok", False)
    pay = caps.get("pay_api", False)
    
    if net and oll and pay: return "FULL"
    if net and oll and not pay: return "FREE"
    if net and not oll and pay: return "CLOUD"
    if not net and oll: return "LOCAL"
    return "OFFLINE"

def check_all() -> dict:
    """Run all checks and compute mode."""
    t0 = time.time()
    
    caps = {
        "ts": time.time(),
        "network": check_network(),
        "ollama": check_ollama(),
        "pay_api": check_pay_api(),
        "free_apis": check_free_apis(),
        "proxy": check_proxy(),
    }
    caps["mode"] = compute_mode(caps)
    caps["elapsed_ms"] = int((time.time() - t0) * 1000)
    
    # Mode-specific info
    modes = {
        "FULL":   {"emoji": "🟢", "desc": "Tutto disponibile", "limitations": [], "suggestions": ["Usa /zero per risparmiare su task semplici"]},
        "FREE":   {"emoji": "🟡", "desc": "Solo provider gratuiti", "limitations": ["DeepSeek Pro non disponibile"], "suggestions": ["Usa ensemble per qualità"]},
        "CLOUD":  {"emoji": "🟠", "desc": "Solo cloud (no locale)", "limitations": ["Ollama offline"], "suggestions": ["Riavvia Ollama: ollama serve"]},
        "LOCAL":  {"emoji": "🔵", "desc": "Solo locale (offline)", "limitations": ["Nessuna rete", "Niente web search"], "suggestions": ["Cache aggressiva attiva"]},
        "OFFLINE":{"emoji": "🔴", "desc": "Nessuna risorsa disponibile", "limitations": ["Tutto offline"], "suggestions": ["Operazioni su file locali"]},
    }
    caps["mode_info"] = modes.get(caps["mode"], modes["OFFLINE"])
    
    with open(CAPABILITIES_FILE, 'w') as f:
        json.dump(caps, f, indent=2)
    
    return caps

if __name__ == "__main__":
    result = check_all()
    print(f"[capabilities] Mode={result['mode']} ({result['mode_info']['emoji']}) "
          f"Net={'✅' if result['network'] else '❌'} "
          f"Ollama={'✅' if result['ollama']['ok'] else '❌'} "
          f"Pay={'✅' if result['pay_api'] else '❌'} "
          f"Free={result['free_apis']['count']} "
          f"({result['elapsed_ms']}ms)")
