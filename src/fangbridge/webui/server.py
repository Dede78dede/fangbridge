# mypy: ignore-errors
"""FangBridge WebUI — FastAPI + Jinja2 + HTMX.
Lightweight web dashboard for FangBridge v7.0.0+.
Zero JS dependencies (HTMX is 14KB served as static file).
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time

from html import escape

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

# Add FangBridge to path
SRC = os.path.expanduser("~/.deepseek/src")
sys.path.insert(0, SRC)

from fangbridge.utils.config_loader import cfg

app = FastAPI(title="FangBridge WebUI", version="7.0.0")

# Static
BASE = os.path.dirname(os.path.abspath(__file__))
app.mount("/static", StaticFiles(directory=os.path.join(BASE, "static")), name="static")

def _html(page: str) -> HTMLResponse:
    with open(os.path.join(BASE, "templates", page)) as f:
        return HTMLResponse(f.read())

# ── Pages ──────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def dashboard():
    return _html("dashboard.html")

@app.get("/memory", response_class=HTMLResponse)
async def memory_page():
    return _html("memory.html")

@app.get("/debate", response_class=HTMLResponse)
async def debate_page():
    return _html("debate.html")

@app.get("/plugins", response_class=HTMLResponse)
async def plugins_page():
    return _html("plugins.html")

@app.get("/chat", response_class=HTMLResponse)
async def chat_page():
    return _html("chat.html")

@app.get("/logs", response_class=HTMLResponse)
async def logs_page():
    return _html("logs.html")

@app.get("/settings", response_class=HTMLResponse)
async def settings_page():
    return _html("settings.html")

@app.get("/hands", response_class=HTMLResponse)
async def hands_page():
    return _html("hands.html")

@app.get("/mcp", response_class=HTMLResponse)
async def mcp_page():
    return _html("mcp.html")

@app.get("/patterns", response_class=HTMLResponse)
async def patterns_page():
    return _html("patterns.html")

@app.get("/engram", response_class=HTMLResponse)
async def engram_page():
    return _html("engram.html")

@app.get("/wiki", response_class=HTMLResponse)
async def wiki_page():
    return _html("wiki.html")

@app.get("/work", response_class=HTMLResponse)
async def work_page():
    return _html("work.html")

@app.get("/router", response_class=HTMLResponse)
async def router_page():
    return _html("router.html")

@app.get("/bridge", response_class=HTMLResponse)
async def bridge_page():
    return _html("bridge.html")

@app.get("/agents", response_class=HTMLResponse)
async def agents_page():
    return _html("agents.html")

@app.get("/defense", response_class=HTMLResponse)
async def defense_page():
    return _html("defense.html")

@app.get("/math", response_class=HTMLResponse)
async def math_page():
    return _html("math.html")

@app.get("/unified", response_class=HTMLResponse)
async def unified_page():
    return _html("unified.html")

# ── API ─────────────────────────────────────────
@app.get("/api/status")
async def api_status():
    """System health + stats."""
    try:
        from fangbridge.cli.tui import TUIBridge
        async def get():
            tui = TUIBridge()
            status = await tui.status()
            health = await tui.health()
            return {"status": status, "health": health}
        return await get()
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/memory/stats")
async def api_memory_stats():
    """Memory tier statistics."""
    from fangbridge.core.memory_tiers import get_tiered_memory
    mem = get_tiered_memory()
    from fangbridge.core.semantic_cache import get_cache
    cache = get_cache()
    return {
        "tiers": mem.stats(),
        "cache": cache.stats(),
    }

@app.get("/api/memory/l0")
async def api_memory_l0(limit: int = 20):
    """Recent L0 raw entries."""
    from fangbridge.core.memory_tiers import get_tiered_memory
    return get_tiered_memory().get_l0(limit=limit)

@app.get("/api/memory/l1")
async def api_memory_l1(query: str = "", limit: int = 10):
    """Search L1 atomic facts."""
    from fangbridge.core.memory_tiers import get_tiered_memory
    return get_tiered_memory().search_l1(query, limit=limit)

@app.get("/api/memory/l2")
async def api_memory_l2(limit: int = 5):
    """Recent L2 scenario summaries."""
    from fangbridge.core.memory_tiers import get_tiered_memory
    return get_tiered_memory().get_l2(limit=limit)

@app.get("/api/memory/l3")
async def api_memory_l3():
    """L3 user profile as HTML."""
    from fangbridge.core.memory_tiers import get_tiered_memory
    profile = get_tiered_memory().get_profile()
    if not profile:
        return HTMLResponse('<div style="color:#8b949e;padding:12px">No traits yet.</div>')
    html = ''
    for trait, data in profile.items():
        html += f'<div class="entry"><span class="content"><b>{trait}</b>: {data["value"]}</span></div>'
    return HTMLResponse(html)

@app.post("/api/memory/l3/update")
async def api_memory_l3_update(trait: str = "", value: str = ""):
    """Update user profile trait."""
    from fangbridge.core.memory_tiers import get_tiered_memory
    mem = get_tiered_memory()
    mem.update_profile(trait, value, confidence=0.9)
    profile = mem.get_profile()
    html = ''
    for t, d in profile.items():
        html += f'<div class="entry"><span class="content"><b>{t}</b>: {d["value"]}</span></div>'
    return HTMLResponse(html)

# Store debate results for history
_debate_history: list[dict] = []

@app.post("/api/debate")
async def api_debate_run(topic: str, rounds: int = 2):
    """Run a multi-agent debate."""
    from fangbridge.patterns.debate import DebateChain
    chain = DebateChain(rounds=rounds)
    result = await chain.run(topic)
    _debate_history.append({"topic": topic, "ts": time.time(), "result": result})

    # Build HTML response
    html = f'<h3 style="color:#58a6ff">Topic: {topic}</h3>'
    for h in result.get("history", []):
        side = "pro" if h["agent"] == "proponent" else "con"
        html += f'<div class="argument {side}"><div class="role">{h["agent"].upper()} (Round {h["round"]})</div>{h["argument"][:500]}</div>'
    html += f'<div class="verdict"><h3>Verdict</h3>{result.get("verdict", "No verdict")[:1000]}</div>'
    html += f'<div style="color:#8b949e;font-size:.8em;margin-top:8px">Elapsed: {result.get("elapsed_ms", 0)}ms | Rounds: {result.get("rounds", 0)}</div>'
    return HTMLResponse(html)

@app.get("/api/plugins")
async def api_plugins():
    """List registered plugins."""
    from fangbridge.core.plugin_manager import get_plugin_manager
    return get_plugin_manager().list_plugins()

@app.get("/api/sync")
async def api_sync():
    """Memory sync status."""
    from fangbridge.core.memory_sync import get_sync
    return get_sync().status()

@app.get("/api/gateway")
async def api_gateway():
    """LLM Gateway status."""
    from fangbridge.core.gateway import LLMGateway
    gw = LLMGateway()
    return {"best_free": gw._best_free(), "failures": gw._failures}



# ── System Control ───────────────────────────
@app.post("/api/system/clear-cache")
async def system_clear_cache():
    """Clear the semantic cache."""
    from fangbridge.core.semantic_cache import get_cache
    cache = get_cache()
    cache.clear()
    return {"status": "ok", "message": "Semantic cache cleared"}

@app.post("/api/system/compact")
async def system_compact():
    """Compact conversation history."""
    from fangbridge.utils.compaction import get_compactor
    compactor = get_compactor()
    stats = compactor.stats()
    return {"status": "ok", "compactions": stats["compactions"], "tokens_saved": stats["tokens_saved"]}

@app.get("/api/system/health")
async def system_health():
    """Full system health check."""
    import psutil
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    return {
        "ram_percent": ram.percent,
        "ram_free_gb": round(ram.available / 1024**3, 1),
        "disk_percent": disk.percent,
        "disk_free_gb": round(disk.free / 1024**3, 1),
        "cpu_percent": psutil.cpu_percent(interval=0.5),
    }


# ── Log Viewer ───────────────────────────────
@app.get("/api/logs")
async def api_logs(level: str = "all"):
    """Return recent logs as HTML, filtered by level."""
    import glob
    log_dir = os.path.expanduser("~/.deepseek/logs")
    log_files = sorted(glob.glob(f"{log_dir}/*.log"), key=os.path.getmtime, reverse=True)[:3]

    lines = []
    for lf in log_files:
        try:
            with open(lf) as f:
                content = f.read()
            for line in content.strip().split("\n")[-50:]:
                if not line.strip():
                    continue
                # Determine level
                line_level = "INFO"
                for lvl in ["ERROR", "WARN", "INFO", "DEBUG"]:
                    if lvl in line:
                        line_level = lvl
                        break
                if level != "all" and line_level != level:
                    continue
                lines.append((line_level, line[:200]))
        except Exception:
            pass

    if not lines:
        return HTMLResponse('<div class="log-line">No log entries found.</div>')

    html = ""
    for lvl, text in lines[-30:]:
        html += f'<div class="log-line {lvl}">{text}</div>'
    return HTMLResponse(html)


# ── API Configuration ────────────────────────
@app.get("/api/providers")
async def api_providers():
    """List configured LLM providers and their status."""
    import os
    providers = {}
    for name, env_var in [("gemini", "GEMINI_API_KEY"), ("deepseek", "DEEPSEEK_API_KEY"), ("openai", "OPENAI_API_KEY")]:
        key = os.environ.get(env_var, "")
        # Also check .env file
        if not key:
            env_file = os.path.expanduser("~/.deepseek/.env")
            if os.path.exists(env_file):
                with open(env_file) as f:
                    for line in f:
                        if line.strip().startswith(f"{env_var}="):
                            key = "***configured***"
                            break
        providers[name] = {"configured": bool(key), "masked": key[:8] + "..." if key else "not set"}

    from fangbridge.core.gateway import LLMGateway
    gw = LLMGateway()
    providers["best_free"] = gw._best_free()
    providers["failures"] = gw._failures

    return JSONResponse(providers)

@app.post("/api/config/set-key")
async def api_set_key(provider: str = "", api_key: str = ""):
    """Set an API key in the .env file."""
    if not provider or not api_key:
        return JSONResponse({"error": "provider and api_key required"}, status_code=400)

    env_file = os.path.expanduser("~/.deepseek/.env")
    os.makedirs(os.path.dirname(env_file), exist_ok=True)

    # Read existing
    lines = []
    if os.path.exists(env_file):
        with open(env_file) as f:
            lines = f.readlines()

    env_var = f"{provider.upper()}_API_KEY"
    updated = False
    for i, line in enumerate(lines):
        if line.strip().startswith(f"{env_var}="):
            lines[i] = f"{env_var}={api_key}\n"
            updated = True
            break

    if not updated:
        lines.append(f"{env_var}={api_key}\n")

    with open(env_file, 'w') as f:
        f.writelines(lines)

    return JSONResponse({"status": "ok", "provider": provider, "configured": True})


# ── Hands API ────────────────────────────────
@app.get("/api/hands/list")
async def api_hands_list():
    """List all hands from Scheduler with live status."""
    try:
        from fangbridge.hands.scheduler import Scheduler
        s = Scheduler()
        hands = await s.list_hands()
        status = await s.status()

        if not hands:
            return HTMLResponse('<div style="color:var(--mu);padding:12px">No hands registered.</div>')

        html = f'<div style="margin-bottom:8px">Active: {status["active"]}/{status["total_hands"]} | Trigger-only: {status["trigger_only"]}</div>'
        html += '<table><tr><th>Hand</th><th>Interval</th><th>Description</th></tr>'
        for h in hands:
            name = h.get("name", "?")
            interval = h.get("interval_sec", 0)
            desc = h.get("description", "")[:60]
            icon = "🔄" if interval > 0 else "⚡"
            html += f'<tr><td>{icon} {name}</td><td>{interval}s</td><td style="font-size:.85em;color:var(--mu)">{desc}</td></tr>'
        html += '</table>'
        return HTMLResponse(html)
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">Error loading hands: {str(e)[:200]}</div>')

# ── MCP List API ─────────────────────────────
@app.get("/api/mcp/list")
async def api_mcp_list():
    """List all MCP servers from mcp.json."""
    import json
    import os
    cfg_path = os.path.expanduser("~/.deepseek/mcp.json")
    if not os.path.exists(cfg_path):
        return HTMLResponse('<div>mcp.json not found</div>')
    with open(cfg_path) as f:
        m = json.load(f)
    servers = m.get("servers", {})
    html = '<table><tr><th>Server</th><th>Status</th><th>Command</th></tr>'
    for name, cfg in sorted(servers.items()):
        disabled = cfg.get("disabled", False)
        cmd = cfg.get("command", cfg.get("url", "?"))
        status = '<span class="badge off">OFF</span>' if disabled else '<span class="badge on">ON</span>'
        html += f'<tr><td>{name}</td><td>{status}</td><td style="font-size:.8em;color:var(--mu)">{str(cmd)[:50]}</td></tr>'
    html += f'</table><div style="margin-top:8px;color:var(--mu)">Total: {len(servers)} servers</div>'
    return HTMLResponse(html)

# ── Patterns API ─────────────────────────────
@app.post("/api/patterns/run")
async def api_patterns_run(pattern: str = "sequential", query: str = ""):
    """Run a pattern chain."""
    if not query:
        return HTMLResponse('<div style="color:var(--rd)">Query required</div>')
    try:
        if pattern == "sequential":
            from fangbridge.patterns.sequential import SequentialChain
            result = await SequentialChain().run(query)
        elif pattern == "roma":
            from fangbridge.patterns.roma import ROMAChain
            result = await ROMAChain().run(query)
        elif pattern == "mixture":
            from fangbridge.patterns.mixture import MixtureChain
            result = await MixtureChain(top_k=3).run(query)
        elif pattern == "distillation":
            from fangbridge.patterns.distillation import DistillationChain
            result = await DistillationChain().run(query)
        else:
            return HTMLResponse(f'<div style="color:var(--rd)">Unknown pattern: {pattern}</div>')
        # Serialize result (handle SharedContext and similar objects)
        if hasattr(result, 'to_dict'):
            result_dict = result.to_dict()
        elif isinstance(result, dict):
            result_dict = result
        else:
            result_dict = {"result": str(result)[:1000]}

        # Auto-save to memory
        try:
            from fangbridge.core.memory_tiers import get_tiered_memory
            mem = get_tiered_memory()
            mem.store_l0(f"[{pattern}] {query}", agent="user")
            mem.store_l0(json.dumps(result_dict)[:500], agent=pattern)
        except Exception: pass
        return HTMLResponse(f'<div style="white-space:pre-wrap;font-size:.9em">{json.dumps(result_dict, indent=2, default=str)[:2000]}</div>')
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">Error: {e}</div>')

# ── Engram API ──────────────────────────────
@app.get("/api/engram/search")
async def api_engram_search(q: str = ""):
    """Search engram memory."""
    if not q:
        return HTMLResponse('<div style="color:var(--mu)">Type to search...</div>')
    try:
        from fangbridge.core.engram import Engram
        e = Engram()
        results = e.search(q) if e.available else []
        if not results:
            return HTMLResponse(f'<div style="color:var(--mu)">No results for "{q}"</div>')
        html = ''
        for r in results[:10]:
            html += f'<div style="padding:8px;border-bottom:1px solid var(--bd)"><b>{r.get("title","?")}</b><br><span style="font-size:.85em;color:var(--mu)">{r.get("content","")[:200]}</span></div>'
        return HTMLResponse(html)
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">Error: {e}</div>')

# ── Wiki API ────────────────────────────────
@app.get("/api/wiki/search")
async def api_wiki_search(q: str = ""):
    """Search WikiLLM."""
    if not q:
        return HTMLResponse('<div style="color:var(--mu)">Type to search...</div>')
    try:
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        results = wiki.search(q)
        if not results:
            return HTMLResponse(f'<div style="color:var(--mu)">No results for "{q}"</div>')
        html = ''
        for r in results[:10]:
            html += f'<div style="padding:8px;border-bottom:1px solid var(--bd)"><b>{r.get("title","?")}</b></div>'
        return HTMLResponse(html)
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">Error: {e}</div>')

@app.post("/api/wiki/create")
async def api_wiki_create(title: str = "", content: str = ""):
    """Create WikiLLM entry."""
    if not title or not content:
        return HTMLResponse('<div style="color:var(--rd)">Title and content required</div>')
    try:
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        wiki.create(title, content)
        return HTMLResponse(f'<div style="color:var(--gn)">Created: {title}</div>')
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">Error: {e}</div>')


# ── Work API ────────────────────────────────
@app.post("/api/work/submit")
async def api_work_submit(task: str = "", priority: str = "normal"):
    """Submit a work item to the dispatcher."""
    if not task:
        return HTMLResponse('<div style="color:var(--rd)">Task required</div>')
    try:
        import uuid

        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        item = WorkItem(id=str(uuid.uuid4())[:8], task=task, payload={"priority": priority})
        dp.submit(item)
        return HTMLResponse(f'<div style="color:var(--gn)">Submitted: {task[:60]} [{priority}]</div>')
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">Error: {e}</div>')

@app.get("/api/work/status")
async def api_work_status():
    """Work queue status."""
    try:
        from fangbridge.core.work import WorkDispatcher
        dp = WorkDispatcher()
        s = dp.status()
        html = f'<div>Pending: {s.get("pending",0)} | Running: {s.get("running",0)} | Done: {s.get("done",0)}</div>'
        return HTMLResponse(html)
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">{e}</div>')

# ── Router API ──────────────────────────────
@app.get("/api/router/classify")
async def api_router_classify(q: str = ""):
    """Classify query intent."""
    if not q:
        return HTMLResponse('<div style="color:var(--mu)">Type to classify...</div>')
    try:
        from fangbridge.core.router import IntentRouter
        router = IntentRouter()
        intent = router.classify(q)
        html = f'<div><b>Query:</b> {q[:100]}</div><div><b>Intent:</b> {intent}</div>'
        return HTMLResponse(html)
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">{e}</div>')

# ── Bridge API ──────────────────────────────
@app.get("/api/bridge/status")
async def api_bridge_status():
    """Integration bridge status."""
    try:
        from fangbridge.core.bridge import IntegrationBridge
        b = IntegrationBridge()
        status = b.status()
        return HTMLResponse(f'<pre style="font-size:.85em">{json.dumps(status, indent=2, default=str)}</pre>')
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">{e}</div>')


# ── Agents API ──────────────────────────────
@app.post("/api/agents/plan")
async def api_agents_plan(goal: str = ""):
    if not goal: return HTMLResponse('<div style="color:var(--rd)">Goal required</div>')
    try:
        from fangbridge.agents.autonomy import Autonomy
        result = await Autonomy().plan(goal)
        return HTMLResponse(f'<pre style="font-size:.85em">{json.dumps(result, indent=2, default=str)[:1000]}</pre>')
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">{e}</div>')

@app.post("/api/agents/check")
async def api_agents_check(action: str = ""):
    if not action: return HTMLResponse('<div style="color:var(--rd)">Action required</div>')
    try:
        from fangbridge.agents.autonomy import Autonomy
        result = await Autonomy().policy_check(action)
        return HTMLResponse(f'<pre style="font-size:.85em">{json.dumps(result, indent=2, default=str)[:500]}</pre>')
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">{e}</div>')

# ── Defense API ─────────────────────────────
@app.get("/api/defense/status")
async def api_defense_status():
    try:
        from fangbridge.resilience.defense import CircuitBreaker
        cb = CircuitBreaker()
        return HTMLResponse('<div>Circuit Breaker active. Failures tracked per name via check(name, success).</div>')
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">{e}</div>')

# ── Math API ────────────────────────────────
@app.post("/api/math/cosine")
async def api_math_cosine(v1: str = "", v2: str = ""):
    try:
        a = [float(x.strip()) for x in v1.split(",") if x.strip()]
        b = [float(x.strip()) for x in v2.split(",") if x.strip()]
        if len(a) != len(b) or not a:
            return HTMLResponse('<div style="color:var(--rd)">Vectors must be same length (comma-separated numbers)</div>')
        from fangbridge.utils.math_utils import cosine_similarity
        result = cosine_similarity(a, b)
        return HTMLResponse(f'<div>Cosine: <b>{result:.6f}</b></div>')
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">{e}</div>')

@app.post("/api/math/sigmoid")
async def api_math_sigmoid(x: str = ""):
    try:
        from fangbridge.utils.math_utils import sigmoid
        result = sigmoid(float(x))
        return HTMLResponse(f'<div>Sigmoid({x}): <b>{result:.6f}</b></div>')
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">{e}</div>')


# ── Unified Search API (v7.4.0) ────────────
def _render_unified_search_results(q: str, results: list[dict]) -> HTMLResponse:
    if not q:
        return HTMLResponse('<div style="color:var(--mu)">Type to search across all sources...</div>')

    if not results:
        safe_query = escape(str(q))
        return HTMLResponse(f'<div style="color:var(--mu)">No results for "{safe_query}"</div>')

    html = ''
    for r in results[:10]:
        src = r["source"]
        icon = {"memory":"🧠","engram":"📝","wiki":"📚"}.get(src, "📄")
        safe_source = escape(str(src))
        safe_content = escape(str(r.get("content", "")))
        html += f'<div style="padding:8px;border-bottom:1px solid var(--bd)"><span>{icon}</span> <b>[{safe_source}]</b> {safe_content}</div>'
    return HTMLResponse(html)


@app.get("/api/unified/search")
async def api_unified_search(q: str = ""):
    """Search across memory + engram + wiki in one query."""
    if not q:
        return _render_unified_search_results(q, [])

    results = []

    # Memory search
    try:
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        l1_results = mem.search_l1(q, limit=3)
        for r in l1_results:
            results.append({"source": "memory", "content": r.get("fact", "")[:150]})
    except Exception:
        pass

    # Engram search
    try:
        from fangbridge.core.engram import Engram
        e = Engram()
        if e.available:
            engram_results = e.search(q)
            for r in engram_results[:3]:
                results.append({"source": "engram", "content": r.get("content", r.get("title", ""))[:150]})
    except Exception:
        pass

    # Wiki search
    try:
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        wiki_results = wiki.search(q)
        for r in wiki_results[:3]:
            results.append({"source": "wiki", "content": r.get("title", "")[:150]})
    except Exception:
        pass

    return _render_unified_search_results(q, results)


# ── Streaming Chat (v7.4.0) ──────────────────
@app.post("/api/chat/stream")
async def chat_stream(request: Request):
    """Stream LLM response token-by-token via SSE."""
    from fangbridge.core.gateway import LLMGateway

    form = await request.form()
    prompt = form.get("prompt", "")
    provider = form.get("provider", "auto")

    if not prompt.strip():
        return HTMLResponse('<div class="msg system">Please enter a prompt.</div>')

    async def event_stream():
        try:
            gw = LLMGateway()
            result = await gw.call(prompt, provider=provider)
            text = result.get("text", "Error") if result else "Error"
            cached = result.get("cached", False) if result else False
            prov = result.get("provider", "?") if result else "?"

            # Send user message
            safe_prompt = prompt.replace("&", "&amp;").replace("<", "&lt;")
            yield f"data: <div class='msg user'><div class='role'>You</div>{safe_prompt}</div>\n\n"

            # Send assistant response (simulated streaming — split by words)
            words = text.split()
            for i, word in enumerate(words):
                chunk = " ".join(words[:i+1])
                safe_chunk = chunk.replace("&", "&amp;").replace("<", "&lt;")
                meta = f"{prov}" + (" (cached)" if cached else "")
                yield f"data: <div class='msg assistant'><div class='role'>{meta}</div>{safe_chunk}</div>\n\n"
                import asyncio
                await asyncio.sleep(0.05)  # Simulate streaming speed

            # Store in L0
            try:
                from fangbridge.core.memory_tiers import get_tiered_memory
                mem = get_tiered_memory()
                mem.store_l0(prompt, agent="user")
                mem.store_l0(text, agent="assistant")
            except Exception:
                pass

        except Exception as e:
            from fangbridge.core.gateway import friendly_error
            yield f"data: <div class='error'>Error: {friendly_error(str(e))}</div>\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


# ── Export/Import (v7.5.0) ──────────────────
@app.get("/api/export/memory")
async def api_export_memory():
    """Export all memories as JSON."""
    from fangbridge.core.memory import get_memory
    from fangbridge.core.memory_tiers import get_tiered_memory
    from fangbridge.core.semantic_cache import get_cache

    try:
        mem = get_tiered_memory()
        classic = get_memory()
        cache = get_cache()

        # All sync calls — no await needed
        export = {
            "tiers_stats": mem.stats(),
            "l0_entries": mem.get_l0(limit=100) if hasattr(mem, 'get_l0') else [],
            "l3_profile": mem.get_profile() if hasattr(mem, 'get_profile') else {},
            "cache_stats": cache.stats(),
            "classic_memory": str(type(classic).__name__),  # async method, skip
            "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        return JSONResponse(export)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)

@app.get("/api/export/config")
async def api_export_config():
    """Export current configuration."""
    from fangbridge.utils.config_loader import cfg
    return JSONResponse(cfg.all())

# ── Chat API ─────────────────────────────────
_chat_history: list[dict[str, str]] = []

@app.post("/api/chat/send")
async def chat_send(prompt: str, provider: str = "auto"):
    """Send a prompt to LLM Gateway and return response."""
    from fangbridge.core.gateway import LLMGateway
    from fangbridge.core.memory_tiers import get_tiered_memory

    # Store in tiered memory (L0)
    mem = get_tiered_memory()
    mem.store_l0(prompt, agent="user")

    # Call LLM
    gw = LLMGateway()
    result = await gw.call(prompt, provider=provider)

    text = result.get("text", "No response") if result else "Error"
    cached = result.get("cached", False) if result else False
    used_provider = result.get("provider", provider) if result else provider

    # Store response in L0
    mem.store_l0(text, agent="assistant")

    # Build HTML response
    cache_class = " cached" if cached else ""
    html = f'<div class="msg user"><div class="role">You</div>{prompt}</div>\n'
    html += f'<div class="msg assistant{cache_class}"><div class="role">{used_provider}{" (cached)" if cached else ""}</div>{text}</div>'

    return HTMLResponse(html)

@app.get("/api/chat/history")
async def chat_history(limit: int = 20):
    """Return recent chat history as HTML."""
    from fangbridge.core.memory_tiers import get_tiered_memory
    mem = get_tiered_memory()
    entries = mem.get_l0(limit=limit)
    if not entries:
        return HTMLResponse('<div class="msg system">No history yet. Start chatting!</div>')

    html_parts = []
    for e in reversed(entries):
        role = e.get("agent", "user")
        content = e.get("content", "")[:500]
        html_parts.append(f'<div class="msg {role}"><div class="role">{role}</div>{content}</div>')
    return HTMLResponse("\n".join(html_parts))

@app.get("/api/debate/history")
async def api_debate_history():
    """Recent debate history."""
    if not _debate_history:
        return HTMLResponse('<div style="color:#8b949e;padding:12px">No debates yet.</div>')
    html = ''
    for d in reversed(_debate_history[-5:]):
        ts = time.strftime("%H:%M", time.localtime(d["ts"]))
        html += f'<div class="entry"><span class="content">{d["topic"][:80]}</span><span class="meta">{ts} | {d["result"].get("elapsed_ms",0)}ms</span></div>'
    return HTMLResponse(html)

@app.post("/api/chat/clear")
async def chat_clear():
    """Clear chat display (history preserved in L0)."""
    return HTMLResponse('<div class="msg system">Chat cleared. History preserved in memory.</div>')

# ── SSE (Server-Sent Events for live updates) ──
@app.get("/events")
async def sse_events(request: Request):
    """Stream live system status every 5 seconds."""
    async def event_stream():
        while True:
            if await request.is_disconnected():
                break
            try:
                from fangbridge.cli.tui import TUIBridge
                tui = TUIBridge()
                health = await tui.health()
                import psutil
                ram = psutil.virtual_memory()
                cpu = psutil.cpu_percent(interval=1)
                data = json.dumps({
                    "ram_percent": ram.percent,
                    "ram_free_mb": ram.available // 1024 // 1024,
                    "cpu_percent": cpu,
                    "mcp_servers": health.get("mcp_servers", 0),
                    "time": time.strftime("%H:%M:%S"),
                })
                yield f"data: {data}\n\n"
            except Exception:
                pass
            await asyncio.sleep(5)

    return StreamingResponse(event_stream(), media_type="text/event-stream")

# ── Alerting API ────────────────────────────
@app.get("/api/alerts")
async def api_alerts():
    """Current active alerts."""
    try:
        from fangbridge.alerting import get_alert_manager
        am = get_alert_manager()
        am._last_checks = {}  # Force fresh check on API call
        return JSONResponse(am.check_all())
    except Exception as e:
        return JSONResponse({"error": str(e)})

@app.get("/api/alerts/history")
async def api_alerts_history(limit: int = 20):
    """Recent alert history."""
    try:
        from fangbridge.alerting import get_alert_manager
        am = get_alert_manager()
        return JSONResponse(am.get_history(limit))
    except Exception as e:
        return JSONResponse({"error": str(e)})

# ── Metrics API ─────────────────────────────
@app.get("/api/metrics")
async def api_metrics():
    """Real-time metrics snapshot + trends."""
    try:
        from fangbridge.metrics import collect_all, get_trends
        snapshot = collect_all()
        trends = get_trends(limit=20)
        return JSONResponse({"snapshot": snapshot, "trends": trends})
    except Exception as e:
        return JSONResponse({"error": str(e)})

# ── OpenFang API ─────────────────────────────
@app.get("/api/openfang/status")
async def api_openfang_status():
    """OpenFang tools and connectivity."""
    try:
        import json as _json
        import urllib.request
        req = _json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}).encode()
        r = urllib.request.Request("http://127.0.0.1:50051/mcp", data=req,
                                    headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(r, timeout=5) as resp:  # nosec B310
            data = _json.loads(resp.read())
            tools = [t["name"] for t in data.get("result",{}).get("tools",[])]
            return JSONResponse({"available": True, "tools": len(tools), "tool_list": tools[:20]})
    except Exception as e:
        return JSONResponse({"available": False, "error": str(e)[:100]})

@app.post("/api/openfang/exec")
async def api_openfang_exec(tool: str = "", args: str = "{}"):
    """Execute an OpenFang tool."""
    if not tool:
        return HTMLResponse('<div style="color:var(--rd)">Tool required</div>')
    try:
        import json as _json
        import urllib.request
        parsed_args = _json.loads(args) if args else {}
        req = _json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                          "params":{"name": tool, "arguments": parsed_args}}).encode()
        r = urllib.request.Request("http://127.0.0.1:50051/mcp", data=req,
                                    headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(r, timeout=15) as resp:  # nosec B310
            data = _json.loads(resp.read())
            if "result" in data:
                text = data["result"]["content"][0]["text"]
                return HTMLResponse(f'<pre style="font-size:.85em">{text[:2000]}</pre>')
            return HTMLResponse(f'<div style="color:var(--rd)">{data.get("error",{}).get("message","?")}</div>')
    except Exception as e:
        return HTMLResponse(f'<div style="color:var(--rd)">{e}</div>')

# ── Unified Dashboard API ───────────────────
@app.get("/api/dashboard/unified")
async def api_unified_dashboard():
    """Unified dashboard: system + memory + engram + openfang."""
    result = {"ts": time.time(), "sections": {}}

    # System (from TUI bridge :4203)
    try:
        import urllib.request
        r = urllib.request.urlopen("http://localhost:4203/status", timeout=3)  # nosec B310
        data = json.loads(r.read())
        result["sections"]["system"] = {
            "ram": data.get("ram","?"), "disk": data.get("disk","?"),
            "uptime": data.get("uptime","?"), "online": data.get("online","?"),
            "swappiness": data.get("swappiness","?")
        }
    except Exception:
        result["sections"]["system"] = {"error": "TUI bridge offline"}

    # Memory
    try:
        from fangbridge.core.memory_tiers import get_tiered_memory
        mem = get_tiered_memory()
        result["sections"]["memory"] = mem.stats()
    except Exception:
        result["sections"]["memory"] = {"error": "memory unavailable"}

    # OpenFang
    try:
        import json as _json
        import urllib.request
        req = _json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}).encode()
        r = urllib.request.Request("http://127.0.0.1:50051/mcp", data=req,
                                    headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(r, timeout=5) as resp:  # nosec B310
            data = _json.loads(resp.read())
            tools = [t["name"] for t in data.get("result",{}).get("tools",[])]
            result["sections"]["openfang"] = {"available": True, "tools": len(tools)}
    except Exception:
        result["sections"]["openfang"] = {"available": False}

    # Engram
    try:
        engram_bin = "/home/linuxbrew/.linuxbrew/bin/engram"
        if os.path.exists(engram_bin):
            import subprocess
            r = subprocess.run([engram_bin, "search", "a", "--limit", "1"],
                             capture_output=True, text=True, timeout=5)
            result["sections"]["engram"] = {"available": True, "responding": r.returncode == 0}
        else:
            result["sections"]["engram"] = {"available": False}
    except Exception:
        result["sections"]["engram"] = {"available": False}

    return JSONResponse(result)

# ── Run ─────────────────────────────────────────
if __name__ == "__main__":
    from fangbridge.utils.fang_log import get_logger
    try:
        get_logger("webui").info("webui_starting", port=cfg.get('webui.port', 8080))  # Fase 37
    except Exception:
        pass
    import uvicorn
    port = cfg.get("webui.port", 8080)
    host = cfg.get("webui.host", "127.0.0.1")  # Fase28: loopback default; override FB_WEBUI_HOST
    uvicorn.run(app, host=host, port=port, log_level="info")
