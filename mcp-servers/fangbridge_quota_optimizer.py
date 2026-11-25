#!/usr/bin/env python3
"""FangBridge Free Quota Optimizer — 0€, ~25 MB RAM."""
import json, os, time

USAGE_FILE = os.path.expanduser("~/.deepseek/data/gateway_usage.json")
OPTIMIZE_FILE = os.path.expanduser("~/.deepseek/data/quota_optimization.json")

PROVIDER_LIMITS = {
    "gemini": 500, "groq": 10000, "phi4": 100000,
    "mistral": 1000000000, "cerebras": 1000000, "cohere": 1000,
}

def optimize():
    if not os.path.exists(USAGE_FILE):
        return {"status": "no usage data yet"}
    
    with open(USAGE_FILE) as f: usage = json.load(f)
    
    optimization = {"ts": time.time(), "recommendations": [], "priority_order": []}
    day_start = usage.get("day_start", time.time() - 3600)
    elapsed_hours = max((time.time() - day_start) / 3600, 1)
    
    for provider, limit in PROVIDER_LIMITS.items():
        used = usage.get("daily", {}).get(provider, 0)
        remaining = max(limit - used, 0)
        burn_rate = used / elapsed_hours
        hours_left = remaining / burn_rate if burn_rate > 0 else 999
        
        status = "ok"
        if remaining <= 0: status = "exhausted"
        elif remaining < limit * 0.1: status = "low"
        elif hours_left < 6: status = "high_burn"
        
        optimization[provider] = {"used": used, "remaining": remaining, "burn_rate": round(burn_rate,1), "hours_left": round(hours_left,1), "status": status}
        
        if status != "exhausted":
            optimization["priority_order"].append((provider, remaining, hours_left))
    
    optimization["priority_order"].sort(key=lambda x: (x[1], x[2]), reverse=True)
    optimization["priority_order"] = [p[0] for p in optimization["priority_order"]]
    
    for p, data in optimization.items():
        if isinstance(data, dict):
            if data.get("status") == "exhausted":
                optimization["recommendations"].append(f"{p}: exhausted — skip")
            elif data.get("status") == "low":
                optimization["recommendations"].append(f"{p}: low quota ({data['remaining']})")
    
    with open(OPTIMIZE_FILE, 'w') as f: json.dump(optimization, f, indent=2)
    return optimization

if __name__ == "__main__":
    r = optimize()
    print(f"[quota-optimizer] Priority: {r.get('priority_order',[])[:4]}")
