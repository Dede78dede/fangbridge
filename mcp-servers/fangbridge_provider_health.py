#!/usr/bin/env python3
"""FangBridge Provider Health Monitor — 0€, ~30 MB RAM."""
import json
import os
import time
import urllib.error
import urllib.request

QUALITY_FILE = os.path.expanduser("~/.deepseek/data/provider_quality.json")

ENDPOINTS = {
    "gemini": "https://generativelanguage.googleapis.com/v1/models",
    "groq": "https://api.groq.com/openai/v1/models",
    "deepseek": "https://api.deepseek.com/v1/models",
    "openrouter": "https://openrouter.ai/api/v1/models",
    "mistral": "https://api.mistral.ai/v1/models",
}

def check_all():
    results = {}
    for name, url in ENDPOINTS.items():
        t0 = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent":"FB-Health/8.3"}, method="HEAD")
            with urllib.request.urlopen(req, timeout=8) as r:
                results[name] = {"ok": True, "latency_ms": round((time.time()-t0)*1000), "status": r.status}
        except urllib.error.HTTPError as e:
            results[name] = {"ok": True, "latency_ms": round((time.time()-t0)*1000), "status": e.code, "note": "auth ok"}
        except Exception as e:
            results[name] = {"ok": False, "error": str(e)[:60]}

    # Update quality tracking
    quality = {}
    if os.path.exists(QUALITY_FILE):
        with open(QUALITY_FILE) as f: quality = json.load(f)

    for name, status in results.items():
        q = quality.get(name, {"latency_avg":0, "checks":0, "failures":0, "last_ok":0})
        q["checks"] = q.get("checks",0) + 1
        if status.get("ok"):
            lat = status.get("latency_ms", 500)
            q["latency_avg"] = round((q["latency_avg"]*(q["checks"]-1)+lat)/q["checks"],1)
            q["last_ok"] = time.time()
        else:
            q["failures"] = q.get("failures",0) + 1
        quality[name] = q

    with open(QUALITY_FILE, 'w') as f: json.dump(quality, f, indent=2)

    online = sum(1 for s in results.values() if s.get("ok"))
    return {"checked": len(results), "online": online, "latencies": {k:v.get("latency_ms","?") for k,v in results.items()}}

if __name__ == "__main__":
    r = check_all()
    print(f"[provider-health] {r['online']}/{r['checked']} online: {r['latencies']}")
