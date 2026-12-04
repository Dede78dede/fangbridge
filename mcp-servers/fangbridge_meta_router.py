#!/usr/bin/env python3
"""FangBridge Meta-Router v2.2 — 5 tools → 124 servers + MCV Debate."""
import json, sys, os, subprocess, threading, time, hashlib
try:
    import fangbridge_secrets  # noqa: F401 — carica secrets.env se presente
except ImportError:
    pass

REGISTRY_PATH = os.path.expanduser("~/.deepseek/data/meta_registry.json")
GATEWAY_PATH = os.path.expanduser("~/.deepseek/mcp-servers/llm_gateway.py")

# ═══ ERROR ANALYSIS ═══
def _analyze_failure(server, tool, error_text, latency_ms=0):
    """Analyze + log an MCP failure. Returns analysis dict."""
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_error_analyzer import analyze_failure, error_report
        return analyze_failure(server, tool, error_text, latency_ms)
    except Exception as e:
        return {"category": "ANALYZER_FAILED", "error": str(e)[:100]}

def fang_errors(limit=20):
    """Query the shared error registry."""
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_error_analyzer import error_report
        return error_report(limit)
    except Exception as e:
        return {"error": str(e)[:200]}

# ═══ HEALTH TRACKING ═══
DESTRUCTIVE_TAGS = ["rm", "delete", "elimina", "cancella", "kill", "drop", "format", "truncate", "purge", "remove"]

def _record_result(server, result, latency_ms, tool=""):
    """Record server health + analyze errors after each call."""
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_health import record_success, record_failure
        if isinstance(result, dict) and "error" in result:
            record_failure(server, result.get("error", ""))
            # Self-analysis: classify + log the error
            return _analyze_failure(server, tool, result.get("error", ""), latency_ms)
        else:
            record_success(server, latency_ms)
            return None
    except Exception:
        return None

def _check_destructive(prompt):
    """Detect destructive operations in prompt. Returns list of matches."""
    p = prompt.lower()
    return [tag for tag in DESTRUCTIVE_TAGS if tag in p]

def _security_gate(server, tool, prompt):
    """F1-02/03: gate preventivo. Ritorna None se allow, altrimenti dict DENY."""
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_security import enforcer
        gate = enforcer.check(server=server, tool=tool, prompt=prompt)
        if gate.get("decision") == "allow":
            return None
        return {"error": "DENY", "reason": gate.get("reason"),
                "decision_id": gate.get("decision_id"),
                "risk_class": gate.get("risk_class")}
    except Exception as e:
        return {"error": "DENY", "reason": f"security gate fail-closed: {str(e)[:120]}"}

# ═══ SKILL AUTO-ACTIVATION ═══
def _auto_activate_skills(prompt):
    """Detect and activate relevant skills. Precomputed slice first, full detection fallback."""
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        # P1: slice pre-computato dal hook (salta parse registry 88ms + embedding)
        slice_path = os.path.expanduser("~/.deepseek/data/fangbridge_skill_slice.json")
        d = json.load(open(slice_path))
        if time.time() - d.get("ts", 0) < d.get("fresh_secs", 30) and d.get("skills"):
            from fangbridge_skill_activator import activate_skill
            activated = []
            for s in d["skills"][:5]:
                r = activate_skill(s["name"])
                activated.append({"name": s["name"], **r})
            return {"detected": d["skills"][:5], "activated": activated,
                    "count": len(activated), "source": "precomputed-slice"}
    except Exception:
        pass
    try:
        from fangbridge_skill_activator import auto_activate
        return auto_activate(prompt)
    except Exception as e:
        return {"detected": [], "activated": [], "count": 0, "error": str(e)[:100]}

def fang_health_report(server=None):
    """Health report for all servers or one server."""
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_health import get_all_health, get_metrics, get_health
        if server:
            return {"server": get_health(server), "metrics": get_metrics(server)["per_server"].get(server, {})}
        health = get_all_health()
        metrics = get_metrics()
        status_counts = {"healthy": 0, "degraded": 0, "failing": 0}
        for h in health.values():
            status_counts[h["status"]] += 1
        return {"status_counts": status_counts, "servers": health, "metrics_summary": metrics["summary"]}
    except Exception as e:
        return {"error": str(e)[:200]}

def fang_skills(action="list", skill_name="", search=""):
    """Activate a skill explicitly or list available skills."""
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_skill_activator import activate_skill, list_skills
        if action == "activate" and skill_name:
            return {"activated": activate_skill(skill_name)}
        elif action == "list":
            return list_skills(search)
        else:
            return {"error": "Use action='activate' with skill_name, or action='list' with optional search"}
    except Exception as e:
        return {"error": str(e)[:200]}
_REGISTRY_CACHE = None
_REGISTRY_CACHE_TIME = 0

CATEGORIES = {
    "email":      {"kw": ["email","gmail","mail","inbox","posta","messaggio"], "servers": ["fangbridge-google"], "timeout": 20},
    "drive":      {"kw": ["drive","file","document","archivio","cartella","documento"], "servers": ["fangbridge-google"], "timeout": 20},
    "calendar":   {"kw": ["calendar","event","riunione","calendario","appuntamento"], "servers": ["fangbridge-google"], "timeout": 20},
    "tasks":      {"kw": ["task","todo","attività","promemoria"], "servers": ["fangbridge-google","fangbridge-db"], "timeout": 10},
    "code":       {"kw": ["code","function","python","bug","fix","review","git","repo","codice","funzione","struttura","architettura","dove","chi chiama"], "servers": ["fangbridge-code-agent","fangbridge-code-quality","fangbridge-codegraph"], "timeout": 20},
    "security":   {"kw": ["security","vuln","scan","audit","sicurezza","password"], "servers": ["fangbridge-security-scan","fangbridge-audit"], "timeout": 20},
    "memory":     {"kw": ["remember","recall","memory","engram","ricorda","memoria"], "servers": ["fangbridge-memory","mem-context"], "timeout": 10},
    "system":     {"kw": ["install","apt","docker","shell","command","installa","comando","discover","scan","registra","trova"], "servers": ["fangbridge-os","fangbridge-shell","fangbridge-apt","fangbridge-auto-discovery"], "timeout": 15},
    "web":        {"kw": ["search","web","browser","chrome","cerca","ricerca","notizie","news","articolo","scrape","leggi pagina"], "servers": ["fangbridge-websearch","fangbridge-web-utils"], "timeout": 10},
    "paper":      {"kw": ["paper","arxiv","pubblicazione","scientifico","citazioni","doi","letteratura","accademico","studio","letteratura scientifica"], "servers": ["fangbridge-arxiv"], "timeout": 20},
    "health":     {"kw": ["health","status","diag","error","log","salute","stato","controlla"], "servers": ["fangbridge-doctor"], "timeout": 8},
    "translate":  {"kw": ["translate","italian","english","traduci","inglese","italiano"], "servers": ["fangbridge-it-en-dict"], "timeout": 5},
    "math":       {"kw": ["calculate","math","compute","calcola","formula","semplifica","fattorizza","risolvi","simbolico","verifica identità","sympy"], "servers": ["fangbridge-math","fangbridge-sympy"], "timeout": 10},
    "llm":        {"kw": ["generate","chat","llm","prompt","genera","scrivi","spiega"], "servers": ["llm-gateway"], "timeout": 30},
    "phone":      {"kw": ["phone","android","mobile","telefono","cellulare","sms","bluetooth","sync","notifiche"], "servers": ["fangbridge-android"], "timeout": 15},
    "debate":     {"kw": ["debate","discuss","argue","analyze","verify","fact-check","dibatti","analizza","verifica","pro/contro"], "servers": ["fangbridge-mcv"], "timeout": 60},
    "decide":     {"kw": ["decide","decidi","scegli","scelta","classifica","classify","giudica","valuta","approva","should","judge"], "servers": ["fangbridge-decide"], "timeout": 30},
    "rag":        {"kw": ["cerca nei documenti","documentazione","cosa dice la documentazione","rag","trova nei doc","indicizza"], "servers": ["fangbridge-rag"], "timeout": 60},
}

# F2-05: fonte unica intent catalog (fallback al dict locale se import fallisce)
try:
    from intent_catalog import CATEGORIES as _SHARED_CATEGORIES, ALIASES as INTENT_ALIASES
    CATEGORIES = _SHARED_CATEGORIES
except Exception:
    INTENT_ALIASES = {}

def load_registry():
    global _REGISTRY_CACHE, _REGISTRY_CACHE_TIME
    if _REGISTRY_CACHE is not None and (time.time() - _REGISTRY_CACHE_TIME) < 300:
        return _REGISTRY_CACHE
    if os.path.exists(REGISTRY_PATH):
        with open(REGISTRY_PATH) as f:
            data = json.load(f)
        servers = data.get("servers", data)
        _REGISTRY_CACHE = servers
        _REGISTRY_CACHE_TIME = time.time()
        return servers
    return {}

def classify_intent(prompt):
    p = prompt.lower()
    scored = []
    for cat, data in CATEGORIES.items():
        hits = 0
        for kw in data["kw"]:
            # Word-boundary match: evita che "documentazione" matchi "document"
            # (drive) o che "scarpe" matchi "scarpe" dentro altre parole
            import re as _re
            if _re.search(r'\b' + _re.escape(kw) + r'\b', p):
                hits += 1
        if hits > 0:
            scored.append((hits, data["servers"]))
    scored.sort(reverse=True)
    result = []
    seen = set()
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_health import is_usable
    except Exception:
        is_usable = lambda s: True
    
    for _, servers in scored[:3]:
        for s in servers:
            if s not in seen and is_usable(s):
                result.append(s)
                seen.add(s)
    
    # If all matched servers are failing, use them anyway (degradation)
    if not result:
        for _, servers in scored[:3]:
            for s in servers:
                if s not in seen:
                    result.append(s)
                    seen.add(s)
    
    return result[:5] or ["llm-gateway"]

def resolve_route(prompt):
    """F2-06: classify -> resolve -> validate contro registry. Decisione spiegabile."""
    intents = []
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from intent_catalog import classify_intents as _ci
        intents = _ci(prompt)
    except Exception:
        intents = []
    servers = classify_intent(prompt)
    reg = load_registry()
    valid, invalid = [], []
    for s in servers:
        (valid if s in reg else invalid).append(s)
    if not valid and not invalid:
        valid = ["llm-gateway"]
    return {"intents": intents, "servers": valid, "invalid_servers": invalid,
            "source": "resolve_route", "rationale": "intents=" + ",".join(intents)}


def _pick_tool(server, prompt):
    p = prompt.lower()
    if server == "fangbridge-google":
        if any(k in p for k in ["drive","file","cartella","archivio"]): return "drive_list"
        if any(k in p for k in ["calendar","riunione","calendario"]): return "calendar_upcoming"
        return "gmail_recent"
    if server == "fangbridge-memory": return "memory_retrieve"
    if server == "fangbridge-it-en-dict": return "fast_translate"
    if server == "fangbridge-math-eval": return "math_eval"
    if server == "fangbridge-sympy":
        if "fattor" in p: return "sympy_factor"
        if "espandi" in p or "expand" in p: return "sympy_expand"
        if "risolv" in p or "solv" in p or "=" in p: return "sympy_solve"
        if "verif" in p or "equival" in p or "ident" in p: return "sympy_verify"
        return "sympy_simplify"
    if server == "fangbridge-doctor": return "doctor_check"
    if server == "llm-gateway": return "llm_gateway_call"
    if server == "fangbridge-websearch": return "ddg_search"
    if server == "fangbridge-web-utils":
        if "notiz" in p or "news" in p: return "web_news"
        if "duplicat" in p or "dedup" in p: return "web_dedup"
        return "web_scrape"
    if server == "fangbridge-code-agent": return "code_parse"
    if server == "fangbridge-security-scan": return "security_secrets"
    if server == "fangbridge-mcv": return "fang_debate"
    if server == "fangbridge-rag":
        if "indicizz" in p or "index" in p: return "rag_index"
        return "rag_query"
    if server == "fangbridge-decide": return "fang_decide"
    if server == "fangbridge-arxiv":
        import re
        if "recent" in p or "ultim" in p: return "arxiv_recent"
        if re.search(r"\d{4}\.\d{4,5}", p): return "arxiv_details"
        return "arxiv_search"
    reg = load_registry()
    tools = list(reg.get(server, {}).get("tools", {}).keys())
    return tools[0] if tools else "unknown"

def _build_args(tool, prompt):
    if tool == "arxiv_search":
        # Pulisce i comandi verbali: "cerca paper scientifici su X" → "X"
        import re as _re
        q = prompt.strip()
        for _ in range(6):
            new_q = _re.sub(
                r"^(cerca|search|trova|find|paper|articoli?|scientifici|studios?|su|about)\s+",
                "", q, flags=_re.IGNORECASE)
            if new_q == q:
                break
            q = new_q
        return {"query": q}
    if tool == "arxiv_details":
        import re
        m = re.search(r"\d{4}\.\d{4,5}", prompt)
        return {"arxiv_id": m.group(0) if m else prompt}
    if tool == "arxiv_recent":
        return {"category": prompt, "max_results": 5}
    if tool == "web_scrape":
        import re
        m = re.search(r"https?://\S+", prompt)
        return {"url": m.group(0) if m else prompt}
    if tool == "web_dedup":
        return {"path": os.path.expanduser("~/PhoneBackup"), "min_size": 512}
    if tool == "sympy_solve":
        return {"equation": prompt}
    if tool == "sympy_verify":
        # Split on "vs", "contro", "uguale a" — fallback: whole prompt as expr1
        parts = prompt.split(" vs ", 1) if " vs " in prompt else prompt.split(" contro ", 1)
        if len(parts) == 2:
            return {"expr1": parts[0].strip(), "expr2": parts[1].strip()}
        return {"expr1": prompt, "expr2": "0"}
    if tool in ("sympy_simplify", "sympy_factor", "sympy_expand"):
        # Strip command words from natural-language prompt
        import re as _re
        expr = _re.sub(r"^(semplifica|fattorizza|espandi|calcola|simplify|factor|expand|risolvi|solve)\s+", "", prompt.strip(), flags=_re.IGNORECASE)
        expr = _re.sub(r"^(semplifica l'espressione|semplifica la seguente espressione)\s*:?\s*", "", expr, flags=_re.IGNORECASE)
        return {"expr": expr}
    if tool == "rag_query":
        coll = "kaprekar" if "kaprekar" in prompt.lower() else "fangbridge"
        return {"question": prompt, "collection": coll, "k": 3}
    if tool == "rag_index":
        if "kaprekar" in prompt.lower():
            return {"path": os.path.expanduser("~/kaprekar1/docs"), "collection": "kaprekar"}
        return {"path": os.path.expanduser("~/Scrivania"), "collection": "fangbridge"}
    return {
        "gmail_recent": {"max_results": 5},
        "drive_list": {"max_results": 10},
        "calendar_upcoming": {"max_results": 5},
        "memory_retrieve": {"query": prompt[:120]},
        "fast_translate": {"text": prompt},
        "math_eval": {"expression": prompt},
        "llm_gateway_call": {"prompt": prompt},
        "ddg_search": {"query": prompt},
        "code_parse": {"code": prompt},
        "security_secrets": {"file_content": prompt},
        "doctor_check": {},
        "fang_debate": {"prompt": prompt, "level": 2},
        "fang_decide": {"question": prompt, "state": ""},
    }.get(tool, {"prompt": prompt})

_REGISTRY_HEAL_TIME = 0  # cooldown self-healing (5 min)

def _heal_registry(server):
    """Self-healing: aggiunge un server mancante al registry (scan singolo).
    Aggiorna cache in-process + disco. Ritorna True se guarito.
    Cooldown 5 minuti per evitare scan ripetuti."""
    global _REGISTRY_HEAL_TIME
    now = time.time()
    if now - _REGISTRY_HEAL_TIME < 300:
        return False
    _REGISTRY_HEAL_TIME = now
    try:
        cfg = json.load(open(os.path.expanduser("~/.deepseek/mcp.json")))
        srv = cfg.get("servers", {}).get(server)
        if not srv:
            return False
        args = srv.get("args") or []
        if srv.get("command") == "python3" and args:
            fpath = args[0]
        elif len(args) > 1:
            fpath = args[1]
        else:
            return False
        if fpath.startswith("~"):
            fpath = os.path.expanduser(fpath)
        if not os.path.exists(fpath):
            return False
        payload = '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}\n'
        r = subprocess.run(["python3", fpath], input=payload,
                           capture_output=True, text=True, timeout=10)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp and "tools" in resp["result"]:
                    tools = resp["result"]["tools"]
                    entry = {"path": fpath,
                             "tools": {t["name"]: t.get("description", "")[:100] for t in tools}}
                    reg = load_registry()  # stessa cache in-process
                    reg[server] = entry
                    with open(REGISTRY_PATH, "w") as f:
                        json.dump(reg, f, indent=2)
                    return True
            except Exception:
                pass
    except Exception:
        pass
    return False

def call_server(server, prompt, timeout=10):
    reg = load_registry()
    if server not in reg:
        # SELF-HEALING: tenta di ricostruire l'entry mancante e riprova
        if _heal_registry(server):
            reg = load_registry()
        if server not in reg:
            result = {"error": f"Server '{server}' not in registry"}
            result["error_analysis"] = _record_result(server, result, 0, "unknown")
            return result
    entry = reg[server]
    tool = _pick_tool(server, prompt)
    args = _build_args(tool, prompt)
    
    # Special: MCV debate is handled in-process
    if server == "fangbridge-mcv":
        try:
            sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
            from fangbridge.mcv import debate
            return debate(prompt, level=args.get("level", 2))
        except Exception as e:
            return {"error": f"Debate failed: {str(e)[:200]}"}
    
    import time as _time
    _t0 = _time.time()
    payload = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":tool,"arguments":args}})
    try:
        r = subprocess.run(['python3', entry['path']], input=payload + '\n',
                          capture_output=True, text=True, timeout=timeout)
        _latency = round((_time.time() - _t0) * 1000)
        for line in r.stdout.strip().split('\n'):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    text = resp["result"]["content"][0]["text"]
                    result = json.loads(text) if isinstance(text, str) else text
                    _record_result(server, result, _latency)
                    return result
            except: pass
        result = {"error": "Empty response", "stderr": r.stderr[:200]}
        result["error_analysis"] = _record_result(server, result, _latency, tool)
        return result
    except subprocess.TimeoutExpired:
        result = {"error": f"Timeout ({timeout}s)"}
        result["error_analysis"] = _record_result(server, result, timeout*1000, tool)
        return result
    except Exception as e:
        result = {"error": str(e)[:200]}
        result["error_analysis"] = _record_result(server, result, 0, tool)
        return result

_FANG_CACHE = os.path.expanduser("~/.deepseek/data/fang_call_cache.json")
_FANG_CACHE_TTL = 300  # 5 minuti


_CACHE_LOCK = threading.Lock()


def _cache_key(prompt):
    ver = ""
    try:
        from intent_catalog import catalog_export
        ver = catalog_export().get("version", "")
    except Exception:
        pass
    return hashlib.sha256((prompt.strip().lower() + "|" + ver).encode()).hexdigest()[:16]


def _cache_get(prompt):
    """F2-14: cache read-only, lock, chiave con catalog version."""
    try:
        with _CACHE_LOCK:
            d = json.load(open(_FANG_CACHE))
        hit = d.get(_cache_key(prompt))
        if hit and time.time() - hit.get("ts", 0) < _FANG_CACHE_TTL:
            return hit["result"]
    except Exception:
        pass
    return None


def _cache_set(prompt, result, cacheable=True):
    """F2-14: salva solo se cacheable (read-only), con lock e write atomico."""
    if not cacheable:
        return
    try:
        with _CACHE_LOCK:
            try:
                d = json.load(open(_FANG_CACHE))
            except Exception:
                d = {}
            d[_cache_key(prompt)] = {"ts": time.time(), "result": result}
            if len(d) > 50:
                for old in sorted(d, key=lambda k: d[k]["ts"])[:10]:
                    d.pop(old, None)
            tmp = _FANG_CACHE + ".tmp"
            with open(tmp, "w") as f:
                json.dump(d, f)
            os.replace(tmp, _FANG_CACHE)
    except Exception:
        pass


def _read_prerouted_route(prompt):
    """P0: rotta pre-risolta dal precompute (hook). Valida se fresca <30s
    e coerente (almeno una keyword dell'intento matcha il prompt)."""
    try:
        p = os.path.expanduser("~/.deepseek/data/fangbridge_route_precomputed.json")
        d = json.load(open(p))
        if time.time() - d.get("ts", 0) > d.get("fresh_secs", 30):
            return None
        servers = d.get("servers") or []
        if not servers:
            return None
        # F2-07: catalog version mismatch -> route ignorata (fallback live)
        cat_ver = d.get("catalog_version")
        if cat_ver:
            try:
                sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
                from intent_catalog import catalog_export
                if catalog_export().get("version") != cat_ver:
                    return None
            except Exception:
                return None
        # canonicalizza alias (arxiv -> paper) prima del match
        intents = d.get("intents", [])
        try:
            sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
            from intent_catalog import canonicalize as _canon
            intents = [_canon(i) for i in intents]
        except Exception:
            pass
        m = prompt.lower()
        route_ok = any(
            kw in m
            for intent in intents
            for kw in CATEGORIES.get(intent, {}).get("kw", [])
        )
        if not route_ok:
            return None
        reg = load_registry()
        return [s for s in servers if s in reg]
    except Exception:
        return None


def fang_call(prompt):
    # P1: semantic cache — prompt identico → risposta istantanea
    cached = _cache_get(prompt)
    if cached is not None:
        return {**cached, "cached": True}

    # F1-02/03: gate preventivo PRIMA di routing/dispatch
    gate = _security_gate("meta-router", "fang_call", prompt)
    if gate is not None:
        return gate

    # P0: rotta pre-risolta dal precompute, fallback a classificazione live
    route_source = "reclassified"
    route_intents = []
    servers = _read_prerouted_route(prompt)
    if servers is None:
        rr = resolve_route(prompt)
        servers = rr["servers"]
        route_intents = rr["intents"]
    else:
        route_source = "precomputed"
    results = {}
    errors = []
    threads = []
    lock = threading.Lock()
    
    # Auto-activate skills in a separate thread (parallel with server routing)
    skill_result = [None]
    def skill_worker():
        skill_result[0] = _auto_activate_skills(prompt)
    skill_thread = threading.Thread(target=skill_worker)
    skill_thread.start()
    def worker(srv):
        nonlocal results, errors
        timeout = 10
        for cat_data in CATEGORIES.values():
            if srv in cat_data["servers"]:
                timeout = cat_data["timeout"]
                break
        try:
            r = call_server(srv, prompt, timeout)
            with lock:
                if isinstance(r, dict) and "error" in r:
                    analysis = r.get("error_analysis", {})
                    err_str = f"{srv}: {r['error'][:100]}"
                    if analysis and analysis.get("category"):
                        err_str += f" [{analysis['category']}: {analysis['suggested_fix'][:60]}]"
                    errors.append(err_str)
                else:
                    results[srv] = r
        except Exception as e:
            with lock:
                errors.append(f"{srv}: {str(e)[:100]}")
    for srv in servers:
        t = threading.Thread(target=worker, args=(srv,))
        threads.append(t)
        t.start()
    for t in threads:
        t.join(timeout=35)
    skill_thread.join(timeout=10)
    
    activated_names = [s.get("name") for s in (skill_result[0] or {}).get("activated", [])]
    destructive = _check_destructive(prompt)
    response = {"mode":"parallel","matched_servers":servers,"successful":len(results),"total":len(servers),"results":results,"errors":errors if errors else None,"route_intents":route_intents}
    if destructive:
        response["warning"] = f"Operazione potenzialmente distruttiva rilevata: {', '.join(destructive)}. Verifica prima di procedere."
    response["activated_skills"] = activated_names
    response["skill_detection"] = skill_result[0] if skill_result[0] else None
    response["route_source"] = route_source
    # F2-14: cache solo read-only (no write/destructive intents)
    write_intents = {"system", "phone", "tasks"}
    cacheable = not errors and not destructive and not (set(route_intents) & write_intents)
    if cacheable:
        _cache_set(prompt, response, cacheable=True)
    return response

def _resolve_pipe_step(step):
    """F2-09: risolve alias/categoria -> lista server reali (fallback: id diretto)."""
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from intent_catalog import CATEGORIES as _CATS, ALIASES as _ALIASES
        c = _ALIASES.get(step, step)
        if c in _CATS:
            return _CATS[c]["servers"]
    except Exception:
        pass
    return [step]


def fang_pipe(servers, prompt, stop_on_error=True):
    gate = _security_gate("meta-router", "fang_pipe", prompt)
    if gate is not None:
        return gate
    chain = []
    current = prompt
    reg = load_registry()
    for i, step in enumerate(servers):
        resolved = _resolve_pipe_step(step)
        valid = [s for s in resolved if s in reg]
        if not valid:
            chain.append({"step": i + 1, "server": step, "error": f"server non registrato: {step}"})
            if stop_on_error:
                break
            continue
        server = valid[0]
        timeout = 10
        for cat_data in CATEGORIES.values():
            if server in cat_data["servers"]:
                timeout = cat_data["timeout"]
                break
        result = call_server(server, str(current)[:3000], timeout)
        chain.append({"step": i + 1, "server": server, "input_preview": str(current)[:100], "output": result})
        if isinstance(result, dict) and "error" in result:
            if stop_on_error:
                break
        else:
            current = json.dumps(result, ensure_ascii=False)[:2000]
    return {"mode": "sequential", "pipeline": servers, "steps": len(chain), "chain": chain,
            "final_output": chain[-1].get("output") if chain else None,
            "stopped_early": len(chain) < len(servers)}

def fang_debate(prompt, level=2):
    sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
    from fangbridge.mcv import debate
    return debate(prompt, level=level)

def _extract_json_array(text):
    """Estrae un array JSON di stringhe dal testo del modello (robusto)."""
    t = str(text)
    try:
        d = json.loads(t)
        if isinstance(d, list):
            return [str(x)[:300] for x in d]
        if isinstance(d, dict) and "subtasks" in d:
            return [str(x)[:300] for x in d["subtasks"]]
    except Exception:
        pass
    import re
    m = re.search(r"\[.*\]", t, re.DOTALL)
    if m:
        try:
            arr = json.loads(m.group(0))
            if isinstance(arr, list):
                return [str(x)[:300] for x in arr]
        except Exception:
            pass
    lines = [l.strip() for l in t.splitlines() if l.strip() and l[0].isdigit()]
    if lines:
        return [re.sub(r"^\d+[\.\)]\s*", "", l)[:300] for l in lines[:4]]
    return []

def fang_recursive(task, max_depth=2, context=""):
    """Decompose → execute in parallelo → synthesize (1 livello).

    F2-13: max_depth e' un budget di decomposizione (1..3 sottotask), non una
    ricorsione illimitata. Tutto via gateway free. Budget finito garantito."""
    t0 = time.time()
    if not task:
        return {"error": "task vuoto"}
    base = (str(context)[:2000] + "\n\n" if context else "") + str(task)[:800]

    # 1. DECOMPOSE — max 3 sottotask: meno burst sui provider free anonimi
    deco_prompt = ("Decomponi il task seguente in 2-3 sottotask indipendenti e concisi. "
                   "Rispondi SOLO con un array JSON di stringhe.\n\n" + base)
    deco = call_server("llm-gateway", deco_prompt, 45)
    subtasks = _extract_json_array(deco.get("text", "")) if isinstance(deco, dict) else []
    if not subtasks:
        subtasks = [task]  # degradazione: esegui il task intero
    # F2-13: max_depth 1..3 -> cap sottotask (budget finito)
    cap = max(1, min(3, int(max_depth or 2)))
    subtasks = subtasks[:cap]

    # 2. EXECUTE (parallelo)
    results = {}
    errors = []
    lock = threading.Lock()
    def worker(i, st):
        prompt = (str(context)[:1500] + "\n\nSottotask: " if context else "Sottotask: ") + st
        r = call_server("llm-gateway", prompt, 60)
        with lock:
            if isinstance(r, dict) and "error" in r:
                errors.append(str(r["error"])[:80])
            elif isinstance(r, dict) and "exhausted" in str(r.get("text", "")).lower():
                errors.append("provider esauriti")  # placeholder, non contenuto reale
            else:
                results[i] = r.get("text", str(r)) if isinstance(r, dict) else str(r)
    threads = [threading.Thread(target=worker, args=(i, st)) for i, st in enumerate(subtasks)]
    # Stagger: avvio scaglionato di 1.5s — evita il burst simultaneo che
    # fa scattare i rate-limit dei provider free anonimi
    for t in threads:
        t.start()
        time.sleep(1.5)
    for t in threads:
        t.join(timeout=65)

    if not results:
        return {"error": "tutti i sottotask falliti", "errors": errors,
                "latency_ms": round((time.time() - t0) * 1000)}

    # 3. SYNTHESIZE (context-folding) — con retry: il burst parallelo può
    # esaurire i provider free, i breaker si resettano dopo qualche secondo.
    # Truncazione stretta: i provider free anonimi rifiutano input >~1000 token.
    parts = "\n\n---\n\n".join(
        f"Sottotask {i+1}: {subtasks[i][:80]}\n{results[i][:600]}" for i in results)
    synth_prompt = ("Sintetizza i risultati parziali in una risposta unica e ben organizzata "
                    "per il task originale. Integra i punti utili.\n\nTask: "
                    + str(task)[:300] + "\n\nRisultati parziali:\n" + parts[:2500])
    final = None
    for attempt in range(3):
        final = call_server("llm-gateway", synth_prompt, 70)
        text = final.get("text", "") if isinstance(final, dict) else str(final)
        if isinstance(final, dict) and "error" in final:
            time.sleep(8)  # breaker/rate-limit: attendi il reset
            continue
        if not text.strip() or "exhausted" in text.lower():
            time.sleep(8)
            continue
        break
    if final is None:
        final = {"text": "", "error": "synthesis fallita dopo 3 tentativi"}

    # DEGRADAZIONE: se la sintesi fallisce (provider free esauriti dal burst),
    # restituisci la fusione diretta dei risultati dei sottotask — il loop
    # non deve mai perdere il lavoro già fatto.
    final_text = final.get("text", "") if isinstance(final, dict) else str(final)
    if not final_text.strip() or "exhausted" in final_text.lower() or "error" in str(final):
        merged = "\n\n".join(
            f"### Sottotask {i+1}: {subtasks[i][:80]}\n{results[i][:800]}" for i in results)
        final_text = merged
        method = "recursive-loop-degraded"
    else:
        method = "recursive-loop"

    return {
        "text": final_text,
        "method": method,
        "subtasks": len(subtasks),
        "completed": len(results),
        "errors": errors or None,
        "latency_ms": round((time.time() - t0) * 1000),
        "cost": 0.0,
    }

def fang_help():
    reg = load_registry()
    cats = {}
    for name, data in sorted(CATEGORIES.items()):
        cats[name] = {"keywords_sample": data["kw"][:4], "servers": len(data["servers"])}
    return {"categories":cats,"total_categories":len(CATEGORIES),"servers_available":len(reg),"modes":["fang_call","fang_pipe","fang_debate"]}

def fang_status():
    reg = load_registry()
    return {"registry_servers":len(reg),"registry_tools":sum(len(v.get("tools",{})) for v in reg.values()),"categories":len(CATEGORIES)}

def fang_servers(query="", category=None, risk=None, offset=0, limit=20):
    """Discovery specialisti: filtrabile (query/category/risk) e paginata (offset/limit).

    Conteggi derivati dal registry, mai hardcoded. Non espone path sensibili.
    """
    reg = load_registry()
    q = (query or "").lower()
    cat = (category or "").lower()
    items = []
    for name, entry in sorted(reg.items()):
        tools = entry.get("tools", {}) if isinstance(entry, dict) else {}
        tool_names = sorted(tools.keys())
        if q:
            hit = q in name.lower() or any(
                q in tn.lower() or q in (d or "").lower() for tn, d in tools.items())
            if not hit:
                continue
        if cat and cat not in name.lower() and not any(tn.lower().startswith(cat) for tn in tool_names):
            continue
        if risk:
            try:
                from fangbridge_security import enforcer
                if enforcer.classify("", name) != risk:
                    continue
            except Exception:
                continue
        items.append({"name": name, "tool_count": len(tool_names), "tools": tool_names})
    total = len(items)
    page = items[offset:offset + limit]
    return {"total": total, "offset": offset, "limit": limit,
            "has_more": offset + limit < total, "servers": page}

# ─── Orchestrator layer integrated (import, no subprocess, no code duplication) ───
ORCH_MODULES = {
    "orchestrator": "fangbridge_orchestrator",
    "cli-orchestrator": "fangbridge_cli_orchestrator",
    "orchestrator-manager": "fangbridge_orchestrator_manager",
    "skill-orch": "fangbridge_skill_orch",
    "sequential": "fangbridge_sequential",
    "pipelines": "fangbridge_pipelines",
    "agent-spawner": "fangbridge_agent_spawner",
    "agent-bridge": "fangbridge_agent_bridge",
    "autonomous-executor": "fangbridge_autonomous_executor",
    "planner": "fangbridge_planner",
    "distillation": "fangbridge_distillation",
    "marag": "fangbridge_marag",
    "session": "fangbridge_session",
    "self-healing": "fangbridge_self_healing",
    "predictive": "fangbridge_predictive",
    "predictive-prefetch": "fangbridge_predictive_prefetch",
    "sentinel": "fangbridge_sentinel",
    "cross": "fangbridge_cross",
    "cross-level": "fangbridge_cross_level",
    "decision": "fangbridge_decision_engine",
}
_ORCH_CACHE = {}
_ORCH_LOCK = threading.Lock()

def fang_orch(server, tool, args=None):
    """Dispatch a tool to an integrated orchestrator module (import-based)."""
    gate = _security_gate(server, tool, json.dumps(args or {}))
    if gate is not None:
        return gate
    import importlib
    mod_name = ORCH_MODULES.get(server)
    if not mod_name:
        return {"error": f"Unknown orchestrator '{server}'. Available: {sorted(ORCH_MODULES)}"}
    if mod_name not in _ORCH_CACHE:
        with _ORCH_LOCK:
            if mod_name not in _ORCH_CACHE:
                sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
                try:
                    _ORCH_CACHE[mod_name] = importlib.import_module(mod_name)
                except Exception as e:
                    return {"error": f"Cannot load orchestrator '{server}': {str(e)[:200]}"}
    try:
        resp = _ORCH_CACHE[mod_name].handle({"jsonrpc":"2.0","id":1,"method":"tools/call",
                                              "params":{"name":tool,"arguments":args or {}}})
        content = (resp or {}).get("result", {}).get("content", [])
        if content:
            txt = content[0].get("text", "")
            try:
                return json.loads(txt)
            except Exception:
                return {"text": txt}
        return {"error": (resp or {}).get("error", {}).get("message", "no result")}
    except Exception as e:
        return {"error": f"Orch call '{server}:{tool}' failed: {str(e)[:200]}"}

def fang_auto_orchestrate():
    """Run the central autonomous orchestrator (health+debug+audit+compact+fix+learn+distill+debate)."""
    return fang_orch("orchestrator", "orchestrate", {})



def _ollama_generate(prompt, model="qwen2.5:0.5b", timeout=40):
    """Ollama locale via HTTP (0€). Ritorna (text, ok, latency_ms)."""
    import urllib.request
    t0 = time.time()
    try:
        data = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
        req = urllib.request.Request("http://localhost:11434/api/generate", data=data,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            resp = json.loads(r.read())
            return resp.get("response", ""), True, int((time.time() - t0) * 1000)
    except Exception as e:
        return str(e), False, int((time.time() - t0) * 1000)


def _gateway_generate(prompt, provider=None, timeout=60):
    """llm-gateway (free providers). Ritorna (text, ok, latency_ms)."""
    t0 = time.time()
    args = {"prompt": prompt}
    if provider:
        args["provider"] = provider
    req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                      "params": {"name": "llm_gateway_call", "arguments": args}}) + "\n"
    gw = os.path.join(os.path.expanduser("~/.deepseek/mcp-servers"), "llm_gateway.py")
    try:
        r = subprocess.run(["python3", gw], input=req, capture_output=True, text=True, timeout=timeout)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    content = resp["result"]["content"][0]["text"]
                    data = json.loads(content) if isinstance(content, str) else content
                    if isinstance(data, dict):
                        if data.get("error"):
                            return str(data.get("error")), False, int((time.time() - t0) * 1000)
                        text = data.get("response") or data.get("text") or data.get("answer") or json.dumps(data)
                        return text, True, int((time.time() - t0) * 1000)
                    return str(data), True, int((time.time() - t0) * 1000)
            except Exception:
                pass
        return "no response", False, int((time.time() - t0) * 1000)
    except Exception as e:
        return str(e), False, int((time.time() - t0) * 1000)


def fang_llm(prompt, complexity=None, model=None):
    """Free-first LLM con fallback automatico.

    Catena: Ollama locale (0€) -> gateway free (auto) -> pollinations -> errore.
    Ritorna: answer, provider, model, fallback (bool), chain (diagnostica), latency_ms.
    """
    prompt = (prompt or "").strip()
    if not prompt:
        return {"error": "prompt vuoto"}
    words = len(prompt.split())
    ollama_model = model or ("qwen2.5:0.5b" if words <= 30 else "gemma3:1b")
    chain = []

    text, ok, lat = _ollama_generate(prompt, ollama_model)
    chain.append({"step": "ollama", "model": ollama_model, "ok": ok, "latency_ms": lat})
    if ok and text.strip():
        return {"answer": text.strip(), "provider": "ollama", "model": ollama_model,
                "fallback": False, "latency_ms": lat, "chain": chain}

    text, ok, lat = _gateway_generate(prompt)
    chain.append({"step": "gateway-free", "ok": ok, "latency_ms": lat})
    if ok and text.strip():
        return {"answer": text.strip(), "provider": "gateway-free", "model": "auto",
                "fallback": True, "latency_ms": lat, "chain": chain}

    text, ok, lat = _gateway_generate(prompt, provider="pollinations")
    chain.append({"step": "pollinations", "ok": ok, "latency_ms": lat})
    if ok and text.strip():
        return {"answer": text.strip(), "provider": "pollinations", "model": "pollinations",
                "fallback": True, "latency_ms": lat, "chain": chain}

    return {"error": "tutti i fallback esauriti", "chain": chain}

def handle(req):
    m = req.get("method","")
    p = req.get("params",{})
    rid = req.get("id",1)
    # MCP handshake: initialize is required by strict clients (CodeWhale 0.8.60)
    if m == "initialize":
        client_ver = p.get("protocolVersion", "2025-11-25")
        return {"jsonrpc":"2.0","id":rid,"result":{
            "protocolVersion": client_ver,
            "capabilities":{"tools":{}},
            "serverInfo":{"name":"fangbridge-meta-router","version":"2.5"}}}
    if m.startswith("notifications/"):
        return None  # notifications get no response
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"fang_call","description":"Call FangBridge specialists in PARALLEL. Use for: reading emails, checking drive/calendar, searching web, translating, system commands. Describe what you need.","inputSchema":{"type":"object","properties":{"prompt":{"type":"string"}},"required":["prompt"]}},
            {"name":"fang_pipe","description":"SEQUENTIAL pipeline: each server feeds the next. Use for: get emails→translate them, fetch code→review→fix.","inputSchema":{"type":"object","properties":{"servers":{"type":"array","items":{"type":"string"}},"prompt":{"type":"string"}},"required":["servers","prompt"]}},
            {"name":"fang_debate","description":"Multi-turn Consensus Voting debate. 6 free providers, 4 quality levels. Auto-degrades. Use for: complex questions, pros/cons analysis, fact-checking, verifying claims.","inputSchema":{"type":"object","properties":{"prompt":{"type":"string"},"level":{"type":"integer","description":"0=fast, 1=self-critique, 2=debate, 3=full MCV"}},"required":["prompt"]}},
            {"name":"fang_help","description":"Show all FangBridge categories and capabilities (count derived).","inputSchema":{"type":"object","properties":{}}},
            {"name":"fang_status","description":"Health overview: servers, tools, categories count.","inputSchema":{"type":"object","properties":{}}},
            {"name":"fang_skills","description":"Manage the skills: list them or activate one explicitly. Auto-activation already happens on every fang_call based on your prompt.","inputSchema":{"type":"object","properties":{"action":{"type":"string","description":"'list' to show skills, 'activate' to load one"},"skill_name":{"type":"string","description":"Skill name to activate (e.g. 'security-scan')"},"search":{"type":"string","description":"Filter skills by keyword"}}}},
            {"name":"fang_health","description":"Server health report: success rates, health scores (healthy/degraded/failing), latency percentiles p50/p95/p99. Use when a server seems slow or errors appear.","inputSchema":{"type":"object","properties":{"server":{"type":"string","description":"Optional: health for a single server only"}}}},
            {"name":"fang_errors","description":"Error registry: all MCP errors logged with root-cause analysis and suggested fixes. Use when something failed or to check system error history.","inputSchema":{"type":"object","properties":{"limit":{"type":"integer","description":"Max errors to analyze (default 20)"}}}},
            {"name":"fang_recursive","description":"Recursive task decomposition loop via free gateway providers. Decomposes a task into subtasks, executes them in parallel, synthesizes a final answer. Use for: analysis of documents/configs, multi-step research, comparing approaches. €0.","inputSchema":{"type":"object","properties":{"task":{"type":"string","description":"The task to decompose and execute"},"context":{"type":"string","description":"Optional: background material (config, docs, text) to analyze"},"max_depth":{"type":"integer","description":"Max recursion depth (default 2)"}},"required":["task"]}},
            {"name":"fang_orch","description":"Dispatch a tool to the integrated orchestrator layer: agent-bridge, skill-orch, sentinel, predictive, autonomous-executor, pipelines, planner, distillation, marag, session, self-healing, cross, decision, orchestrator, cli-orchestrator, orchestrator-manager, sequential, agent-spawner. Pass server + tool + args.","inputSchema":{"type":"object","properties":{"server":{"type":"string"},"tool":{"type":"string"},"args":{"type":"object"}},"required":["server","tool"]}},
            {"name":"fang_auto_orchestrate","description":"Run all autonomous tasks in priority order (health, debug, audit, compact, fix, learn, distill, debate). 0 token cost.","inputSchema":{"type":"object","properties":{}}},
            {"name":"fang_servers","description":"Paginated discovery of specialists in the router registry (name + tools), filterable by query/category/risk. Counts derived from registry, never hardcoded.","inputSchema":{"type":"object","properties":{"query":{"type":"string","description":"Filter: server name, tool name or description"},"category":{"type":"string","description":"Filter by category/tool prefix"},"risk":{"type":"string","description":"Filter by risk class"},"offset":{"type":"integer","description":"Pagination offset (default 0)"},"limit":{"type":"integer","description":"Page size (default 20)"}}}},
            {"name":"fang_llm","description":"Free-first LLM answer with automatic fallback: Ollama local (0euro) -> gateway free -> pollinations. Returns answer + provider + fallback chain. Use to get a zero-cost answer for simple/medium tasks.","inputSchema":{"type":"object","properties":{"prompt":{"type":"string"},"model":{"type":"string","description":"Optional Ollama model override"}},"required":["prompt"]}},
        ]}}
    if m == "tools/call":
        tool = p.get("name","")
        args = p.get("arguments",{})
        try:
            if tool == "fang_call": result = fang_call(args.get("prompt",""))
            elif tool == "fang_pipe": result = fang_pipe(args.get("servers",[]), args.get("prompt",""))
            elif tool == "fang_debate": result = fang_debate(args.get("prompt",""), args.get("level",2))
            elif tool == "fang_help": result = fang_help()
            elif tool == "fang_status": result = fang_status()
            elif tool == "fang_skills": result = fang_skills(args.get("action","list"), args.get("skill_name",""), args.get("search",""))
            elif tool == "fang_health": result = fang_health_report(args.get("server"))
            elif tool == "fang_errors": result = fang_errors(args.get("limit", 20))
            elif tool == "fang_recursive": result = fang_recursive(args.get("task",""), args.get("max_depth",2), args.get("context",""))
            elif tool == "fang_orch": result = fang_orch(args.get("server",""), args.get("tool",""), args.get("args"))
            elif tool == "fang_auto_orchestrate": result = fang_auto_orchestrate()
            elif tool == "fang_servers": result = fang_servers(args.get("query",""), args.get("category"), args.get("risk"), int(args.get("offset",0)), int(args.get("limit",20)))
            elif tool == "fang_llm": result = fang_llm(args.get("prompt",""), args.get("complexity"), args.get("model"))
            else: return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":f"Unknown tool: {tool}"}}
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result,ensure_ascii=False,default=str)}]}}
        except Exception as e:
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"error":str(e)[:200]},ensure_ascii=False)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    for line in sys.stdin:
        if not line.strip(): continue
        try:
            resp = handle(json.loads(line.strip()))
            if resp is None: continue  # notifications: no response
            print(json.dumps(resp, ensure_ascii=False, default=str), flush=True)
        except:
            print(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32700}}), flush=True)
