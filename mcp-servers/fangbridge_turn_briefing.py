#!/usr/bin/env python3
"""
FangBridge Pre-Turn Briefing — genera un riepilogo operativo per il LLM.
Eseguito dal pre-turn hook. Output in ~/.deepseek/data/turn_briefing.json.
Il LLM DEVE leggere questo file all'inizio di ogni turno.
"""
import json, os, time, subprocess

BRIEFING_FILE = os.path.expanduser("~/.deepseek/data/turn_briefing.json")

def generate():
    briefing = {
        "ts": time.strftime("%H:%M:%S"),
        "actions_required": [],
        "context_available": {},
        "routing_decision": {},
        "cache_status": {},
    }
    
    # ═══ 1. SEMANTIC CACHE ═══
    try:
        cache_file = os.path.expanduser("~/.deepseek/data/semantic_cache.json")
        with open(cache_file) as f:
            cache = json.load(f)
        briefing["cache_status"] = {
            "entries": len(cache.get("entries", [])),
            "hits": cache.get("hits", 0),
            "misses": cache.get("misses", 0),
            "tokens_saved": cache.get("tokens_saved", 0),
        }
    except:
        briefing["cache_status"] = {"entries": 0}
    
    # ═══ 2. SKILL DETECTION ═══
    try:
        det_file = os.path.expanduser("~/.deepseek/data/skill_detection.json")
        with open(det_file) as f:
            det = json.load(f)
        briefing["skill_detection"] = {
            "version": det.get("detector_version", "?"),
            "method": det.get("method", "?"),
            "complexity": det.get("complexity", {}).get("level", "SIMPLE"),
            "skills_detected": [s["name"] for s in det.get("activate", [])[:5]],
            "auto_spawn_ready": [s["name"] for s in det.get("activate", []) if s.get("confidence", 0) > 0.50],
        }
        # Action: if auto_spawn_ready, spawn agents
        if briefing["skill_detection"]["auto_spawn_ready"]:
            briefing["actions_required"].append({
                "action": "agent_open",
                "targets": briefing["skill_detection"]["auto_spawn_ready"],
                "reason": f"Skills with confidence > 0.50: spawn ECC agents in parallel"
            })
    except:
        briefing["skill_detection"] = {"status": "not yet run"}
    
    # ═══ 3. MEMORY / ENGRAM CONTEXT ═══
    try:
        with open(os.path.expanduser("~/.deepseek/memory.md")) as f:
            mem = f.read()
        # Extract key priorities
        priorities = [l for l in mem.split('\n') if l.startswith('| PR-')]
        briefing["memory"] = {"priorities_active": len(priorities), "file": "memory.md"}
    except:
        briefing["memory"] = {"status": "unavailable"}
    
    try:
        eng_file = os.path.expanduser("~/.deepseek/data/engram_context.json")
        with open(eng_file) as f:
            eng = json.load(f)
        briefing["engram"] = {"entries_available": len(eng) if isinstance(eng, list) else 1}
        if isinstance(eng, list) and eng:
            briefing["actions_required"].append({
                "action": "fang_engram_search",
                "query": "recent context",
                "reason": f"{len(eng)} Engram entries available for cross-session context"
            })
    except:
        briefing["engram"] = {"status": "not pre-fetched"}
    
    # ═══ 4. GATEWAY STATUS ═══
    try:
        usage_file = os.path.expanduser("~/.deepseek/data/gateway_usage.json")
        with open(usage_file) as f:
            usage = json.load(f)
        briefing["gateway"] = {
            "providers_available": 15,
            "free_remaining": sum(1 for k, v in usage.get("daily", {}).items() if v < 100),
        }
    except:
        briefing["gateway"] = {"status": "usage data not available"}
    
    # ═══ 5. WEB SOCKET EVENTS ═══
    try:
        ws_file = os.path.expanduser("~/.deepseek/data/ws_events.json")
        with open(ws_file) as f:
            ws = json.load(f)
        if isinstance(ws, list) and ws:
            briefing["websocket"] = {"events_pending": len(ws)}
        elif isinstance(ws, dict) and ws.get("status"):
            briefing["websocket"] = ws
    except:
        briefing["websocket"] = {"status": "no events"}
    
    # ═══ 6. AUTONOMOUS RESULTS ═══
    try:
        auto_file = os.path.expanduser("~/.deepseek/data/autonomous_results.json")
        with open(auto_file) as f:
            auto = json.load(f)
        briefing["autonomous"] = {
            "last_run": auto.get("ts", "?"),
            "tentacles_executed": auto.get("executed", 0),
            "anomalies": auto.get("anomalies", [])[:3],
        }
    except:
        briefing["autonomous"] = {"status": "no results yet"}
    
    # ═══ 6b. OLLAMA MODELS ═══
    try:
        import urllib.request
        req = urllib.request.Request("http://localhost:11434/api/tags", headers={"User-Agent":"FB/8.3"})
        with urllib.request.urlopen(req, timeout=3) as r:
            models = [m["name"] for m in json.loads(r.read()).get("models", [])]
        briefing["ollama"] = {"models_available": len(models), "models": models}
    except:
        briefing["ollama"] = {"status": "offline"}
    
    # ═══ 6c. SENTINEL ERRORS ═══
    try:
        sentinel_file = os.path.expanduser("~/.deepseek/logs/sentinel.log")
        if os.path.exists(sentinel_file):
            with open(sentinel_file) as f:
                last_lines = f.readlines()[-10:]
            errors = [l for l in last_lines if 'error' in l.lower() or 'anomal' in l.lower()]
            briefing["sentinel"] = {"last_scan_errors": len(errors), "alerts": [l.strip()[:80] for l in errors[:3]]}
    except:
        briefing["sentinel"] = {"status": "no recent scan"}
    
    # ═══ 6d. PROVIDER QUALITY ═══
    try:
        quality_file = os.path.expanduser("~/.deepseek/data/provider_quality.json")
        with open(quality_file) as f:
            quality = json.load(f)
        best = min(quality.items(), key=lambda x: x[1].get("latency_avg", 9999))
        worst = max(quality.items(), key=lambda x: x[1].get("failures", 0))
        briefing["provider_quality"] = {"best": f"{best[0]} ({best[1].get('latency_avg',0)}ms)", "worst": f"{worst[0]} ({worst[1].get('failures',0)} fails)"}
    except:
        briefing["provider_quality"] = {"status": "no data yet"}
    
    # ═══ 6e. QUOTA STATUS ═══
    try:
        quota_file = os.path.expanduser("~/.deepseek/data/quota_optimization.json")
        with open(quota_file) as f:
            quota = json.load(f)
        briefing["quota"] = {"priority": quota.get("priority_order", [])[:3], "recommendations": quota.get("recommendations", [])[:2]}
    except:
        briefing["quota"] = {"status": "no data yet"}
    
    # ═══ 6f. CODEWHALE INSIGHTS ═══
    try:
        insights_file = os.path.expanduser("~/.deepseek/data/codewhale_insights.json")
        with open(insights_file) as f:
            insights = json.load(f)
        briefing["codewhale_insights"] = {"iterations": insights.get("iterations", 0), "latest_health": insights.get("latest", {}).get("analysis", "")[:200]}
    except:
        briefing["codewhale_insights"] = {"status": "not yet run"}
    
    # ═══ 6g. CHROMADB STATUS ═══
    try:
        import chromadb
        client = chromadb.PersistentClient(path=os.path.expanduser("~/.deepseek/data/chromadb"))
        collections = client.list_collections()
        briefing["chromadb"] = {"collections": len(collections), "names": [c.name for c in collections[:5]]}
    except:
        briefing["chromadb"] = {"status": "unavailable"}
    
    # ═══ 6h. CAPABILITIES / MODE ═══
    try:
        caps_file = os.path.expanduser("~/.deepseek/data/capabilities.json")
        if os.path.exists(caps_file):
            with open(caps_file) as f:
                caps = json.load(f)
            briefing["mode"] = {"status": caps.get("mode", "UNKNOWN"),
                               "emoji": caps.get("mode_info", {}).get("emoji", "❓"),
                               "network": caps.get("network", False),
                               "ollama_models": caps.get("ollama", {}).get("models", 0),
                               "pay_available": caps.get("pay_api", False),
                               "free_providers": caps.get("free_apis", {}).get("count", 0)}
    except:
        briefing["mode"] = {"status": "not yet checked"}
    
    # ═══ 7. ROUTING RECOMMENDATION ═══
    complexity = briefing.get("skill_detection", {}).get("complexity", "SIMPLE")
    routing = {
        "SIMPLE": {"provider": "ollama", "model": "qwen2.5:0.5b", "cost": 0, "action": "Direct answer via Ollama"},
        "MEDIUM": {"provider": "gateway", "model": "deepseek-v4-flash", "cost": 0.14, "action": "agent_open + gateway call"},
        "COMPLEX": {"provider": "gateway", "model": "deepseek-v4-pro", "cost": 0.43, "action": "parallel agents + debate + ensemble"},
    }
    briefing["routing_decision"] = routing.get(complexity, routing["SIMPLE"])
    
    # ═══ 7a. CHROMADB CONTEXT — recent documents from team memory ═══
    try:
        import chromadb
        client = chromadb.PersistentClient(path=os.path.expanduser("~/.deepseek/data/chromadb"))
        try:
            col = client.get_collection("team_memory")
            recent = col.get(limit=3)
            if recent and recent.get("documents"):
                briefing["chromadb_context"] = {"recent_docs": recent["documents"][:3], "source": "team_memory"}
        except:
            briefing["chromadb_context"] = {"status": "collection empty"}
    except:
        briefing["chromadb_context"] = {"status": "chromadb unavailable"}
    
    # ═══ 7b. DECISION ENGINE ═══
    try:
        decision_file = os.path.expanduser("~/.deepseek/data/decision_state.json")
        with open(decision_file) as f:
            decisions = json.load(f)
        briefing["decisions"] = {"alerts": len(decisions.get("alerts", [])), "suggestions": len(decisions.get("suggestions", [])),
                                 "risks": decisions.get("risks", []), "top_action": decisions.get("decisions", [{}])[0].get("action", "none") if decisions.get("decisions") else "none"}
    except:
        briefing["decisions"] = {"status": "not yet analyzed"}
    
    # ═══ 8. CHECKLIST FOR LLM ═══
    briefing["llm_checklist"] = [
        "☐ Read this briefing",
        "☐ Check semantic cache for prompt (sha256 fast path)",
        f"☐ Route as {complexity}: {routing.get(complexity, {}).get('action', '?')}",
        "☐ Search memory+engram for context",
        "☐ Spawn agents for skills with confidence > 0.50",
        "☐ Synthesize response from all sources",
        "☐ Save decision to memory (mem_save)",
    ]
    
    # Save
    with open(BRIEFING_FILE, 'w') as f:
        json.dump(briefing, f, indent=2)
    
    return briefing

if __name__ == "__main__":
    result = generate()
    print(json.dumps(result, indent=2))
