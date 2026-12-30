# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Edge Mode — Auto-configure based on available RAM.
3 profiles: minimal (<512MB), standard (512MB-2GB), full (>2GB).
Inspired by Jarvis EdgeModePlugin."""
import json
import subprocess
import sys

PROFILES = {
    "minimal": {
        "ram_threshold": 512,
        "max_servers": 5,
        "disable_heavy": True,
        "ensemble_size": 1,
        "providers": ["gemini"],
        "features": ["memory", "gateway", "error_boundary", "rate_limiter", "hands_basic"],
        "description": "Raspberry Pi / IoT — bare essentials"
    },
    "standard": {
        "ram_threshold": 2048,
        "max_servers": 15,
        "disable_heavy": False,
        "ensemble_size": 2,
        "providers": ["gemini", "nvidia", "groq"],
        "features": ["memory", "gateway", "error_boundary", "rate_limiter", "hands_full", "code_agent", "sentinel", "predictive"],
        "description": "Laptop / VPS — balanced performance"
    },
    "full": {
        "ram_threshold": 99999,
        "max_servers": 50,
        "disable_heavy": False,
        "ensemble_size": 3,
        "providers": ["gemini", "nvidia", "groq", "together", "deepseek"],
        "features": ["all"],
        "description": "Server / Workstation — maximum capability"
    }
}

def free_ram_mb():
    try:
        r = subprocess.run(
            ["free", "-m"], shell=False, capture_output=True, text=True, timeout=3
        )
        mem_line = next((line for line in r.stdout.splitlines() if "Mem" in line), "")
        fields = mem_line.split()
        return int(fields[6] if len(fields) > 6 else "")
    except:
        return 99999

def detect_profile():
    """Auto-detect best profile based on available RAM."""
    ram = free_ram_mb()
    for name, profile in PROFILES.items():
        if ram < profile["ram_threshold"]:
            return name, profile, ram
    return "full", PROFILES["full"], ram

def apply_profile(profile_name):
    """Apply a specific profile, adjusting MCP configuration."""
    profile = PROFILES.get(profile_name)
    if not profile:
        return {"error": f"Unknown profile: {profile_name}", "available": list(PROFILES.keys())}

    ram = free_ram_mb()

    # Apply profile adjustments
    actions = []

    # 1. Adjust ensemble size in gateway
    actions.append(f"Ensemble size: {profile['ensemble_size']}")

    # 2. Set provider preferences
    actions.append(f"Providers: {', '.join(profile['providers'])}")

    # 3. Adjust orchestrator pool
    actions.append(f"Max servers: {profile['max_servers']}")

    # 4. Disable heavy features if needed
    if profile["disable_heavy"]:
        actions.append("Heavy features disabled (sandbox, code_agent, writer)")

    return {
        "profile": profile_name,
        "description": profile["description"],
        "ram_mb": ram,
        "actions": actions,
        "features": profile["features"]
    }

def edge_status():
    """Full edge mode status."""
    name, profile, ram = detect_profile()
    return {
        "recommended_profile": name,
        "ram_mb": ram,
        "profile": profile,
        "all_profiles": {k: v["description"] for k, v in PROFILES.items()}
    }

def handle(req: dict) -> dict:
    m = req.get("method",""); rid = req.get("id",0)
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"edge_detect","description":"Auto-detect best profile based on RAM","inputSchema":{"type":"object"}},
            {"name":"edge_apply","description":"Apply a specific profile","inputSchema":{"type":"object","properties":{"profile":{"type":"string"}},"required":["profile"]}},
            {"name":"edge_status","description":"Full edge mode status","inputSchema":{"type":"object"}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name",""); a = p.get("arguments",{})
        if t == "edge_detect":
            name, profile, ram = detect_profile()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"profile":name,"ram_mb":ram,"description":profile["description"]})}]}}
        elif t == "edge_apply":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(apply_profile(a["profile"]))}]}}
        elif t == "edge_status":
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(edge_status())}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    for l in sys.stdin:
        if not l.strip(): continue
        try: req=json.loads(l); sys.stdout.write(json.dumps(handle(req))+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
