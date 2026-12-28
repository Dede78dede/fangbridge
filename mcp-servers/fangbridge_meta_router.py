#!/usr/bin/env python3
"""FangBridge Meta-Router v2.2 — 5 tools → 124 servers + MCV Debate."""

import hashlib
import json
import os
import subprocess
import sys
import threading
import uuid
import time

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
        from fangbridge_error_analyzer import analyze_failure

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
DESTRUCTIVE_TAGS = [
    "rm",
    "delete",
    "elimina",
    "cancella",
    "kill",
    "drop",
    "format",
    "truncate",
    "purge",
    "remove",
]


def _record_result(server, result, latency_ms, tool=""):
    """Record server health + analyze errors after each call."""
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_health import record_failure, record_success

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
        return {
            "error": "DENY",
            "reason": gate.get("reason"),
            "decision_id": gate.get("decision_id"),
            "risk_class": gate.get("risk_class"),
        }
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
            return {
                "detected": d["skills"][:5],
                "activated": activated,
                "count": len(activated),
                "source": "precomputed-slice",
            }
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
        from fangbridge_health import get_all_health, get_health, get_metrics

        if server:
            return {
                "server": get_health(server),
                "metrics": get_metrics(server)["per_server"].get(server, {}),
            }
        health = get_all_health()
        metrics = get_metrics()
        status_counts = {"healthy": 0, "degraded": 0, "failing": 0}
        for h in health.values():
            status_counts[h["status"]] += 1
        return {
            "status_counts": status_counts,
            "servers": health,
            "metrics_summary": metrics["summary"],
        }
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
            return {
                "error": "Use action='activate' with skill_name, or action='list' with optional search"
            }
    except Exception as e:
        return {"error": str(e)[:200]}


_REGISTRY_CACHE = None
_REGISTRY_CACHE_TIME = 0

CATEGORIES = {
    "email": {
        "kw": ["email", "gmail", "mail", "inbox", "posta", "messaggio"],
        "servers": ["fangbridge-google"],
        "timeout": 20,
    },
    "drive": {
        "kw": ["drive", "file", "document", "archivio", "cartella", "documento"],
        "servers": ["fangbridge-google"],
        "timeout": 20,
    },
    "calendar": {
        "kw": ["calendar", "event", "riunione", "calendario", "appuntamento"],
        "servers": ["fangbridge-google"],
        "timeout": 20,
    },
    "tasks": {
        "kw": ["task", "todo", "attività", "promemoria"],
        "servers": ["fangbridge-google", "fangbridge-db"],
        "timeout": 10,
    },
    "code": {
        "kw": [
            "code",
            "function",
            "python",
            "bug",
            "fix",
            "review",
            "git",
            "repo",
            "codice",
            "funzione",
            "struttura",
            "architettura",
            "dove",
            "chi chiama",
        ],
        "servers": [
            "fangbridge-code-agent",
            "fangbridge-code-quality",
            "fangbridge-codegraph",
        ],
        "timeout": 20,
    },
    "security": {
        "kw": ["security", "vuln", "scan", "audit", "sicurezza", "password"],
        "servers": ["fangbridge-security-scan", "fangbridge-audit"],
        "timeout": 20,
    },
    "memory": {
        "kw": ["remember", "recall", "memory", "engram", "ricorda", "memoria"],
        "servers": ["fangbridge-memory", "mem-context"],
        "timeout": 10,
    },
    "system": {
        "kw": [
            "install",
            "apt",
            "docker",
            "shell",
            "command",
            "installa",
            "comando",
            "discover",
            "scan",
            "registra",
            "trova",
        ],
        "servers": [
            "fangbridge-os",
            "fangbridge-shell",
            "fangbridge-apt",
            "fangbridge-auto-discovery",
        ],
        "timeout": 15,
    },
    "web": {
        "kw": [
            "search",
            "web",
            "browser",
            "chrome",
            "cerca",
            "ricerca",
            "notizie",
            "news",
            "articolo",
            "scrape",
            "leggi pagina",
        ],
        "servers": ["fangbridge-websearch", "fangbridge-web-utils"],
        "timeout": 10,
    },
    "paper": {
        "kw": [
            "paper",
            "arxiv",
            "pubblicazione",
            "scientifico",
            "citazioni",
            "doi",
            "letteratura",
            "accademico",
            "studio",
            "letteratura scientifica",
        ],
        "servers": ["fangbridge-arxiv"],
        "timeout": 20,
    },
    "health": {
        "kw": [
            "health",
            "status",
            "diag",
            "error",
            "log",
            "salute",
            "stato",
            "controlla",
        ],
        "servers": ["fangbridge-doctor"],
        "timeout": 8,
    },
    "translate": {
        "kw": ["translate", "italian", "english", "traduci", "inglese", "italiano"],
        "servers": ["fangbridge-it-en-dict"],
        "timeout": 5,
    },
    "math": {
        "kw": [
            "calculate",
            "math",
            "compute",
            "calcola",
            "formula",
            "semplifica",
            "fattorizza",
            "risolvi",
            "simbolico",
            "verifica identità",
            "sympy",
        ],
        "servers": ["fangbridge-math", "fangbridge-sympy"],
        "timeout": 10,
    },
    "llm": {
        "kw": ["generate", "chat", "llm", "prompt", "genera", "scrivi", "spiega"],
        "servers": ["llm-gateway"],
        "timeout": 30,
    },
    "phone": {
        "kw": [
            "phone",
            "android",
            "mobile",
            "telefono",
            "cellulare",
            "sms",
            "bluetooth",
            "sync",
            "notifiche",
        ],
        "servers": ["fangbridge-android"],
        "timeout": 15,
    },
    "debate": {
        "kw": [
            "debate",
            "discuss",
            "argue",
            "analyze",
            "verify",
            "fact-check",
            "dibatti",
            "analizza",
            "verifica",
            "pro/contro",
        ],
        "servers": ["fangbridge-mcv"],
        "timeout": 60,
    },
    "decide": {
        "kw": [
            "decide",
            "decidi",
            "scegli",
            "scelta",
            "classifica",
            "classify",
            "giudica",
            "valuta",
            "approva",
            "should",
            "judge",
        ],
        "servers": ["fangbridge-decide"],
        "timeout": 30,
    },
    "rag": {
        "kw": [
            "cerca nei documenti",
            "documentazione",
            "cosa dice la documentazione",
            "rag",
            "trova nei doc",
            "indicizza",
        ],
        "servers": ["fangbridge-rag"],
        "timeout": 60,
    },
}

# F2-05: fonte unica intent catalog (fallback al dict locale se import fallisce)
try:
    from intent_catalog import ALIASES as INTENT_ALIASES
    from intent_catalog import CATEGORIES as _SHARED_CATEGORIES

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


def classify_intent(prompt, route=None):
    """Server dalla route canonica unica; health degrada, non riclassifica."""
    if route is None:
        from intent_catalog import classify_route
        route = classify_route(prompt)
    servers = route.get("servers", [])
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_health import is_usable
    except Exception:
        is_usable = lambda s: True
    usable = [s for s in servers if is_usable(s)]
    return (usable or servers)[:5] or ["llm-gateway"]


def resolve_route(prompt):
    """Route canonica -> server validati registry, decisione spiegabile."""
    from intent_catalog import classify_route
    route = classify_route(prompt)
    servers = classify_intent(prompt, route)
    reg = load_registry()
    valid, invalid = [], []
    for s in servers:
        (valid if s in reg else invalid).append(s)
    if not valid and not invalid:
        valid = ["llm-gateway"]
    return {
        "intents": route["intents"],
        "servers": valid,
        "invalid_servers": invalid,
        "source": "resolve_route",
        "catalog_version": route["catalog_version"],
        "confidence": route["confidence"],
        "ambiguous": route["ambiguous"],
        "low_confidence": route["low_confidence"],
        "fallback": route["fallback"],
        "routes": route["routes"],
        "negated_intents": route["negated_intents"],
        "rationale": "intents=" + ",".join(route["intents"]),
    }


def _pick_tool(server, prompt):
    p = prompt.lower()
    if server == "fangbridge-google":
        if any(k in p for k in ["drive", "file", "cartella", "archivio"]):
            return "drive_list"
        if any(k in p for k in ["calendar", "riunione", "calendario"]):
            return "calendar_upcoming"
        return "gmail_recent"
    if server == "fangbridge-memory":
        return "memory_retrieve"
    if server == "fangbridge-it-en-dict":
        return "fast_translate"
    if server == "fangbridge-math-eval":
        return "math_eval"
    if server == "fangbridge-sympy":
        if "fattor" in p:
            return "sympy_factor"
        if "espandi" in p or "expand" in p:
            return "sympy_expand"
        if "risolv" in p or "solv" in p or "=" in p:
            return "sympy_solve"
        if "verif" in p or "equival" in p or "ident" in p:
            return "sympy_verify"
        return "sympy_simplify"
    if server == "fangbridge-doctor":
        return "doctor_check"
    if server == "llm-gateway":
        return "llm_gateway_call"
    if server == "fangbridge-websearch":
        return "ddg_search"
    if server == "fangbridge-web-utils":
        if "notiz" in p or "news" in p:
            return "web_news"
        if "duplicat" in p or "dedup" in p:
            return "web_dedup"
        return "web_scrape"
    if server == "fangbridge-code-agent":
        return "code_parse"
    if server == "fangbridge-security-scan":
        return "security_secrets"
    if server == "fangbridge-mcv":
        return "fang_debate"
    if server == "fangbridge-rag":
        if "indicizz" in p or "index" in p:
            return "rag_index"
        return "rag_query"
    if server == "fangbridge-decide":
        return "fang_decide"
    if server == "fangbridge-arxiv":
        import re

        if "recent" in p or "ultim" in p:
            return "arxiv_recent"
        if re.search(r"\d{4}\.\d{4,5}", p):
            return "arxiv_details"
        return "arxiv_search"
    # Fase61: nessun fallback primo-tool — server non noto/gestito -> None
    return None


def _build_args(tool, prompt):
    if tool == "arxiv_search":
        # Pulisce i comandi verbali: "cerca paper scientifici su X" → "X"
        import re as _re

        q = prompt.strip()
        for _ in range(6):
            new_q = _re.sub(
                r"^(cerca|search|trova|find|paper|articoli?|scientifici|studios?|su|about)\s+",
                "",
                q,
                flags=_re.IGNORECASE,
            )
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
        parts = (
            prompt.split(" vs ", 1) if " vs " in prompt else prompt.split(" contro ", 1)
        )
        if len(parts) == 2:
            return {"expr1": parts[0].strip(), "expr2": parts[1].strip()}
        return {"expr1": prompt, "expr2": "0"}
    if tool in ("sympy_simplify", "sympy_factor", "sympy_expand"):
        # Strip command words from natural-language prompt
        import re as _re

        expr = _re.sub(
            r"^(semplifica|fattorizza|espandi|calcola|simplify|factor|expand|risolvi|solve)\s+",
            "",
            prompt.strip(),
            flags=_re.IGNORECASE,
        )
        expr = _re.sub(
            r"^(semplifica l'espressione|semplifica la seguente espressione)\s*:?\s*",
            "",
            expr,
            flags=_re.IGNORECASE,
        )
        return {"expr": expr}
    if tool == "rag_query":
        coll = "kaprekar" if "kaprekar" in prompt.lower() else "fangbridge"
        return {"question": prompt, "collection": coll, "k": 3}
    if tool == "rag_index":
        if "kaprekar" in prompt.lower():
            return {
                "path": os.path.expanduser("~/kaprekar1/docs"),
                "collection": "kaprekar",
            }
        return {"path": os.path.expanduser("~/Desktop"), "collection": "fangbridge"}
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
        r = subprocess.run(
            ["python3", fpath],
            input=payload,
            capture_output=True,
            text=True,
            timeout=10,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp and "tools" in resp["result"]:
                    tools = resp["result"]["tools"]
                    entry = {
                        "path": fpath,
                        "tools": {
                            t["name"]: t.get("description", "")[:100] for t in tools
                        },
                    }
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
    if tool is None:
        result = {"error": f"No tool dispatch for server '{server}'"}
        result["error_analysis"] = _record_result(server, result, 0, "no_dispatch")
        return result
    gate = _security_gate(server, tool, prompt)
    if gate is not None:
        return gate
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
    _t0 = _time.monotonic()
    command = entry.get("command")
    cmd_args = entry.get("args") if isinstance(entry.get("args"), list) else []
    if isinstance(command, str) and command:
        argv = [command] + [str(a) for a in cmd_args]
    elif isinstance(entry.get("path"), str) and entry["path"].endswith(".py"):
        argv = ["python3", entry["path"]]
    elif isinstance(entry.get("path"), str) and entry["path"]:
        argv = [entry["path"]]
    else:
        result = {"error": f"No invocation for server '{server}'"}
        result["error_analysis"] = _record_result(server, result, 0, tool)
        return result
    payload = "\n".join(json.dumps(x) for x in (
        {"jsonrpc":"2.0","id":1,"method":"initialize","params":{
            "protocolVersion":"2024-11-05","capabilities":{},
            "clientInfo":{"name":"fangbridge-meta-router","version":"1"}}},
        {"jsonrpc":"2.0","method":"notifications/initialized","params":{}},
        {"jsonrpc":"2.0","id":2,"method":"tools/call",
         "params":{"name":tool,"arguments":args}},
    )) + "\n"
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from fangbridge_proc import run_bounded
        env = dict(os.environ)
        if isinstance(entry.get("env"), dict): env.update(entry["env"])
        r = run_bounded(argv, timeout=timeout, input_text=payload, env=env,
                        output_cap=1_000_000)
        _latency = round(( _time.monotonic() - _t0) * 1000)
        if r["timed_out"]:
            result = {"error": f"Timeout ({timeout}s)"}
            result["error_analysis"] = _record_result(server, result, _latency, tool)
            return result
        for line in r["stdout"].splitlines():
            try:
                resp = json.loads(line)
                if resp.get("id") == 2 and "result" in resp:
                    text = resp["result"]["content"][0]["text"]
                    result = json.loads(text) if isinstance(text, str) else text
                    _record_result(server, result, _latency)
                    return result
                if resp.get("id") == 2 and "error" in resp:
                    result = {"error": str(resp["error"])[:200]}
                    result["error_analysis"] = _record_result(server, result, _latency, tool)
                    return result
            except Exception:
                pass
        result = {"error": "Empty response", "stderr": r["stderr"][:200]}
        result["error_analysis"] = _record_result(server, result, _latency, tool)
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
    # Fase93 trust/policy/registry version: cache invalida se policy,
    # component-state o registry cambiano (hash file, nessun contenuto).
    trust = ""
    try:
        import pathlib
        parts = []
        for rel in ("config/component-state.json", "config/tool-catalog.json",
                    "mcp-catalog.json"):
            fp = pathlib.Path.home() / ".deepseek" / rel
            parts.append(hashlib.sha256(fp.read_bytes()).hexdigest()[:12]
                         if fp.exists() else "missing")
        trust = "trust-policy-registry:" + ":".join(parts)
    except Exception:
        trust = "trust-policy-registry:unknown"
    return hashlib.sha256(
        (prompt.strip().lower() + "|" + ver + "|" + trust).encode()
    ).hexdigest()[:16]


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
    """Pre-route hook valida solo fresca, hash catalogo esatto e coerente.

    Ritorna dict server/intents/version; assenza version = stale, mai
    accettata silenziosamente. La sicurezza resta gate separato.
    """
    try:
        p = os.path.expanduser("~/.deepseek/data/fangbridge_route_precomputed.json")
        with open(p) as f:
            d = json.load(f)
        if time.time() - d.get("ts", 0) > d.get("fresh_secs", 30):
            return None
        servers = d.get("servers") or []
        if not servers:
            return None
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from intent_catalog import canonicalize, catalog_version, classify_route
        if d.get("catalog_version") != catalog_version():
            return None
        intents = [canonicalize(i) for i in d.get("intents", [])]
        live = classify_route(prompt)
        if not intents or not (set(intents) & set(live["intents"])):
            return None
        reg = load_registry()
        valid = [s for s in servers if s in reg]
        if not valid:
            return None
        return {"servers": valid, "intents": intents,
                "catalog_version": d["catalog_version"],
                "confidence": d.get("confidence"),
                "ambiguous": d.get("ambiguous")}
    except Exception:
        return None


def fang_call(prompt):
    # F1-02/03: gate preventivo PRIMA di cache e routing/dispatch
    gate = _security_gate("meta-router", "fang_call", prompt)
    if gate is not None:
        return gate

    # P1: semantic cache — prompt identico → risposta istantanea
    cached = _cache_get(prompt)
    if cached is not None:
        return {**cached, "cached": True}

    # P0: rotta pre-risolta dal precompute, fallback a classificazione live
    route_source = "reclassified"
    route_intents = []
    pre = _read_prerouted_route(prompt)
    if pre is None:
        rr = resolve_route(prompt)
        servers = rr["servers"]
        route_intents = rr["intents"]
    else:
        route_source = "precomputed"
        servers = pre["servers"]
        route_intents = pre["intents"]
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

    activated_names = [
        s.get("name") for s in (skill_result[0] or {}).get("activated", [])
    ]
    destructive = _check_destructive(prompt)
    response = {
        "mode": "parallel",
        "matched_servers": servers,
        "successful": len(results),
        "total": len(servers),
        "results": results,
        "errors": errors if errors else None,
        "route_intents": route_intents,
    }
    if destructive:
        response["warning"] = (
            f"Operazione potenzialmente distruttiva rilevata: {', '.join(destructive)}. Verifica prima di procedere."
        )
    response["activated_skills"] = activated_names
    response["skill_detection"] = skill_result[0] if skill_result[0] else None
    response["route_source"] = route_source
    # F2-14: cache solo read-only (no write/destructive intents)
    safe_read_intents = {"weather", "news", "search", "paper", "arxiv", "docs", "rag", "math", "sympy"}
    cacheable = (
        route_source == "reclassified" and bool(route_intents)
        and set(route_intents) <= safe_read_intents
        and not errors and not destructive
    )
    if cacheable:
        _cache_set(prompt, response, cacheable=True)
    return response


def _resolve_pipe_step(step):
    """F2-09: risolve alias/categoria -> lista server reali (fallback: id diretto)."""
    try:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
        from intent_catalog import ALIASES as _ALIASES
        from intent_catalog import CATEGORIES as _CATS

        c = _ALIASES.get(step, step)
        if c in _CATS:
            return _CATS[c]["servers"]
    except Exception:
        pass
    return [step]


def fang_shadow_decision(prompt):
    """Fase61: decisione shadow — nessun dispatch/cache, solo meta-routing hardening."""
    decision_id = str(uuid.uuid4())
    route = resolve_route(prompt)
    intents = route.get("intents", [])
    servers = route.get("servers", [])
    invalid = list(route.get("invalid_servers", []))
    candidates = []
    for srv in servers:
        tool = _pick_tool(srv, prompt)
        if tool is None:
            invalid.append(srv)
        else:
            candidates.append({"server": srv, "tool": tool})
    gate = _security_gate("meta-router", "fang_shadow_decision", prompt)
    destructive = _check_destructive(prompt)
    pl = prompt.lower()
    secret_markers = ["password", "token", "chiave privata", "private key"]
    data_class = "secret" if any(m in pl for m in secret_markers) else "public"
    confidence = "media" if intents else "bassa"
    return {
        "decision_id": decision_id,
        "candidates": candidates,
        "invalid_servers": invalid,
        "gate": "deny" if gate is not None else "allow",
        "destructive": bool(destructive),
        "data_class": data_class,
        "confidence": confidence,
        "outcome": "unknown",
    }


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
            chain.append(
                {
                    "step": i + 1,
                    "server": step,
                    "error": f"server non registrato: {step}",
                }
            )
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
        chain.append(
            {
                "step": i + 1,
                "server": server,
                "input_preview": str(current)[:100],
                "output": result,
            }
        )
        if isinstance(result, dict) and "error" in result:
            if stop_on_error:
                break
        else:
            current = json.dumps(result, ensure_ascii=False)[:2000]
    return {
        "mode": "sequential",
        "pipeline": servers,
        "steps": len(chain),
        "chain": chain,
        "final_output": chain[-1].get("output") if chain else None,
        "stopped_early": len(chain) < len(servers),
    }


def fang_debate(prompt, level=2):
    gate = _security_gate("meta-router", "fang_debate", prompt)
    if gate is not None:
        return gate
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



def fang_recursive(task, max_depth=2, context="", max_subtasks=None,
                   max_calls=None, deadline_s=120.0, cancel_event=None):
    """Decompose -> execute (bounded parallel) -> synthesize, finite budget.

    Naming (vNext R3 residual): ``max_subtasks`` is the fan-out cap (1..3);
    ``max_depth`` is only a deprecated alias, there is no recursion.
    ``max_calls`` caps total gateway calls (decompose+execute+synthesis
    retries), ``deadline_s`` is a global monotonic deadline and
    ``cancel_event`` (threading.Event, internal callers) stops new work
    cooperatively.  Workers already running are daemon threads bounded by
    the per-call timeout; on deadline their outcome is reported, not hidden.
    """
    gate = _security_gate("meta-router", "fang_recursive", str(task or ""))
    if gate is not None:
        return gate
    if not isinstance(task, str) or not task.strip():
        return {"error": "task vuoto"}
    sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
    from fangbridge.orchestrator_contract import Deadline, RecursiveBudget
    budget, warnings = RecursiveBudget.from_legacy(
        max_depth=max_depth, max_subtasks=max_subtasks,
        max_calls=max_calls, deadline_s=deadline_s)
    deadline = Deadline(budget.deadline_s)
    if cancel_event is not None and cancel_event.is_set():
        deadline.cancel()
    t0 = time.monotonic()
    calls = 0
    base = (str(context)[:2000] + "\n\n" if context else "") + task[:800]
    deco_prompt = (
        "Decomponi il task seguente in 2-3 sottotask indipendenti e concisi. "
        "Rispondi SOLO con un array JSON di stringhe.\n\n" + base)
    calls += 1
    deco = call_server("llm-gateway", deco_prompt,
                       max(1, min(45, int(deadline.remaining()) or 1)))
    subtasks = (_extract_json_array(deco.get("text", ""))
                if isinstance(deco, dict) else [])
    if not subtasks:
        subtasks = [task]
    subtasks = subtasks[:budget.max_subtasks]
    # Reserve at least the execution calls inside max_calls.
    assert budget.max_calls is not None
    executable = max(0, min(len(subtasks), budget.max_calls - calls))
    subtasks = subtasks[:executable]
    results, errors = {}, []
    lock = threading.Lock()

    def worker(i, st):
        if deadline.should_stop():
            with lock:
                errors.append(f"subtask {i+1}: {deadline.status()}")
            return
        prompt = (str(context)[:1500] + "\n\nSottotask: " if context
                  else "Sottotask: ") + st
        r = call_server("llm-gateway", prompt,
                        max(1, min(60, int(deadline.remaining()) or 1)))
        with lock:
            if isinstance(r, dict) and "error" in r:
                errors.append(str(r["error"])[:80])
            elif isinstance(r, dict) and "exhausted" in str(r.get("text", "")).lower():
                errors.append("provider esauriti")
            else:
                results[i] = r.get("text", str(r)) if isinstance(r, dict) else str(r)

    threads = [threading.Thread(target=worker, args=(i, st), daemon=True)
               for i, st in enumerate(subtasks)]
    for idx, th in enumerate(threads):
        if deadline.should_stop():
            errors.append(f"subtask {idx+1}: {deadline.status()}")
            continue
        th.start()
        calls += 1
        if idx + 1 < len(threads):
            # Stagger anti-burst, but never past the global deadline.
            time.sleep(min(1.5, deadline.remaining()))
    for th in threads:
        if th.ident is not None:
            th.join(timeout=deadline.remaining())
    alive = sum(1 for th in threads if th.is_alive())
    ordered = [results[i] for i in sorted(results)]
    if not ordered:
        return {"error": "tutti i sottotask falliti", "errors": errors,
                "status": deadline.status(), "workers_alive": alive,
                "budget": budget.as_dict(calls), "warnings": warnings,
                "latency_ms": round((time.monotonic() - t0) * 1000)}
    parts = "\n\n---\n\n".join(
        f"Sottotask {i+1}: {subtasks[i][:80]}\n{results[i][:600]}"
        for i in sorted(results))
    synth_prompt = (
        "Sintetizza i risultati parziali in una risposta unica e ben organizzata "
        "per il task originale. Integra i punti utili.\n\nTask: "
        + task[:300] + "\n\nRisultati parziali:\n" + parts[:2500])
    final_text, method = "", "recursive-loop-degraded"
    for attempt in range(budget.synthesis_attempts(calls)):
        if deadline.should_stop():
            break
        calls += 1
        final = call_server("llm-gateway", synth_prompt,
                            max(1, min(70, int(deadline.remaining()) or 1)))
        text = final.get("text", "") if isinstance(final, dict) else str(final)
        if isinstance(final, dict) and "error" in final:
            text = ""
        if text.strip() and "exhausted" not in text.lower():
            final_text, method = text, "recursive-loop"
            break
        if attempt + 1 < budget.synthesis_attempts(calls):
            time.sleep(min(8.0, deadline.remaining()))
    if not final_text.strip():
        final_text = "\n\n".join(
            f"### Sottotask {i+1}: {subtasks[i][:80]}\n{results[i][:800]}"
            for i in sorted(results))
    return {"text": final_text, "method": method, "status": deadline.status(),
            "subtasks": len(subtasks), "completed": len(ordered),
            "completed_subtasks": len(ordered), "workers_alive": alive,
            "errors": errors or None, "budget": budget.as_dict(calls),
            "warnings": warnings,
            "latency_ms": round((time.monotonic() - t0) * 1000), "cost": 0.0}


def fang_help():
    reg = load_registry()
    cats = {}
    for name, data in sorted(CATEGORIES.items()):
        cats[name] = {
            "keywords_sample": data["kw"][:4],
            "servers": len(data["servers"]),
        }
    return {
        "categories": cats,
        "total_categories": len(CATEGORIES),
        "servers_available": len(reg),
        "modes": ["fang_call", "fang_pipe", "fang_debate"],
    }


def fang_status():
    reg = load_registry()
    return {
        "registry_servers": len(reg),
        "registry_tools": sum(len(v.get("tools", {})) for v in reg.values()),
        "categories": len(CATEGORIES),
    }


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
                q in tn.lower() or q in (d or "").lower() for tn, d in tools.items()
            )
            if not hit:
                continue
        if (
            cat
            and cat not in name.lower()
            and not any(tn.lower().startswith(cat) for tn in tool_names)
        ):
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
    page = items[offset : offset + limit]
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "has_more": offset + limit < total,
        "servers": page,
    }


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



_ORCH_GATE = None

def _orch_gate():
    global _ORCH_GATE
    if _ORCH_GATE is None:
        sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
        from fangbridge.orchestrator_contract import ConcurrencyGate
        _ORCH_GATE = ConcurrencyGate(max_concurrent=2)
    return _ORCH_GATE


def fang_orch(server, tool, args=None, timeout_s=120.0, queue_timeout_s=5.0):
    """Dispatch to an integrated orchestrator under one explicit contract.

    Validation, bounded concurrency (2, bounded queue wait) and a handler
    deadline.  A timed-out in-process handler cannot be killed safely: the
    result is ``outcome_unknown`` and its daemon thread may still finish
    side effects; the concurrency slot is released only when it returns.
    """
    sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
    from fangbridge.orchestrator_contract import (normalize_orch_response,
                                                  validate_orch_request)
    invalid = validate_orch_request(server, tool, args, ORCH_MODULES)
    if invalid is not None:
        return invalid
    gate = _security_gate(server, tool, json.dumps(args or {}))
    if gate is not None:
        return gate
    import importlib
    mod_name = ORCH_MODULES[server]
    if mod_name not in _ORCH_CACHE:
        with _ORCH_LOCK:
            if mod_name not in _ORCH_CACHE:
                sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
                try:
                    _ORCH_CACHE[mod_name] = importlib.import_module(mod_name)
                except Exception as e:
                    return {"error": "orchestrator_load_failed",
                            "detail": str(e)[:200]}
    concurrency = _orch_gate()
    if not concurrency.acquire(timeout_s=max(0.0, min(float(queue_timeout_s), 30.0))):
        return {"error": "orchestrator_busy", "status": "refused_concurrency",
                "concurrency": concurrency.snapshot()}
    box = {}

    def run():
        try:
            box["resp"] = _ORCH_CACHE[mod_name].handle({
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": tool, "arguments": args or {}}})
        except Exception as e:  # handler failure is data, not a crash
            box["error"] = str(e)[:200]
        finally:
            concurrency.release()

    worker = threading.Thread(target=run, daemon=True)
    t0 = time.monotonic()
    worker.start()
    worker.join(timeout=max(0.01, min(float(timeout_s), 600.0)))
    if worker.is_alive():
        return {"error": "orchestrator_timeout", "status": "outcome_unknown",
                "detail": "handler thread still running; side effects may complete",
                "concurrency": concurrency.snapshot(),
                "latency_ms": round((time.monotonic() - t0) * 1000)}
    if "error" in box:
        return {"error": "orchestrator_failed", "detail": box["error"]}
    result = normalize_orch_response(box.get("resp"))
    result.setdefault("status", "completed")
    result["latency_ms"] = round((time.monotonic() - t0) * 1000)
    return result


def fang_auto_orchestrate():
    """Run the central autonomous orchestrator (health+debug+audit+compact+fix+learn+distill+debate)."""
    return fang_orch("orchestrator", "orchestrate", {})


def _ollama_generate(prompt, model="qwen2.5:0.5b", timeout=40):
    """Ollama locale via HTTP (0€). Ritorna (text, ok, latency_ms)."""
    import urllib.request

    t0 = time.time()
    try:
        data = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=data,
            headers={"Content-Type": "application/json"},
        )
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
    req = (
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "llm_gateway_call", "arguments": args},
            }
        )
        + "\n"
    )
    gw = os.path.join(os.path.expanduser("~/.deepseek/mcp-servers"), "llm_gateway.py")
    try:
        r = subprocess.run(
            ["python3", gw], input=req, capture_output=True, text=True, timeout=timeout
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    content = resp["result"]["content"][0]["text"]
                    data = json.loads(content) if isinstance(content, str) else content
                    if isinstance(data, dict):
                        if data.get("error"):
                            return (
                                str(data.get("error")),
                                False,
                                int((time.time() - t0) * 1000),
                            )
                        text = (
                            data.get("response")
                            or data.get("text")
                            or data.get("answer")
                            or json.dumps(data)
                        )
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
    gate = _security_gate("meta-router", "fang_llm", prompt)
    if gate is not None:
        return gate
    words = len(prompt.split())
    ollama_model = model or ("qwen2.5:0.5b" if words <= 30 else "gemma3:1b")
    chain = []

    text, ok, lat = _ollama_generate(prompt, ollama_model)
    chain.append({"step": "ollama", "model": ollama_model, "ok": ok, "latency_ms": lat})
    if ok and text.strip():
        return {
            "answer": text.strip(),
            "provider": "ollama",
            "model": ollama_model,
            "fallback": False,
            "latency_ms": lat,
            "chain": chain,
        }

    text, ok, lat = _gateway_generate(prompt)
    chain.append({"step": "gateway-free", "ok": ok, "latency_ms": lat})
    if ok and text.strip():
        return {
            "answer": text.strip(),
            "provider": "gateway-free",
            "model": "auto",
            "fallback": True,
            "latency_ms": lat,
            "chain": chain,
        }

    text, ok, lat = _gateway_generate(prompt, provider="pollinations")
    chain.append({"step": "pollinations", "ok": ok, "latency_ms": lat})
    if ok and text.strip():
        return {
            "answer": text.strip(),
            "provider": "pollinations",
            "model": "pollinations",
            "fallback": True,
            "latency_ms": lat,
            "chain": chain,
        }

    return {"error": "tutti i fallback esauriti", "chain": chain}


# Fase22: mappa trigger A-E. Campi: pattern, sequenza, profilo, categoria, stato, confidenza base.
TRIGGER_MAP = [
    # Fase45: RAG simbolico Kaprekar read-only (FTS5+simboli, gate
    # recall@5 0,9667 su 30 query dichiarate, docs/65). Prima del
    # trigger generico: intento retrieval/citazione, non calcolo.
    (
        "rag kaprekar|corpus kaprekar|archivio kaprekar|"
        "kaprekar.*(teorema|definizione|fonte|fonti|citazion|"
        "stato epistemico|letteratura|bibliografia)|"
        "(citazion|fonte|fonti|stato epistemico).*kaprekar",
        [
            ("fangbridge-kaprekar-rag", "kaprekar_rag_search"),
            ("fangbridge-epistemic", "epistemic_check"),
        ],
        "matematica",
        "A",
        "promoted",
        0.96,
    ),
    # Fase32: profilo matematica opt-in (SymPy ristretto + Z3 + epistemic).
    (
        "kaprekar|attrattore|6174",
        [
            ("fangbridge-sympy", "kaprekar_orbit"),
            ("fangbridge-sympy", "kaprekar_classify"),
            ("fangbridge-epistemic", "epistemic_check"),
        ],
        "matematica",
        "A",
        "promoted",
        0.9,
    ),
    # Fase39: Lean LSP minimo, backend assente su local-host -> potential,
    # mai promoted finche' toolchain+lemma verificati (docs/59).
    (
        "lean4|lean 4|prova formale|dimostrazione formale|"
        "verifica formale|assiomi|sorryax|lakefile|mathlib",
        [
            ("fangbridge-lean", "lean_status"),
            ("fangbridge-lean", "lean_diagnostics"),
            ("fangbridge-epistemic", "epistemic_check"),
        ],
        "matematica",
        "A",
        "potential",
        0.8,
    ),
    (
        "simbolico|simbolica|sympy|identita|identità|equazione|equazioni|"
        "fattorizza|derivata|integrale|teorema|dimostra|dimostrazione|"
        "rapporto aureo|fibonacci|controesempio|controesempi|z3|smt|"
        "vincoli matematici",
        [
            ("fangbridge-sympy", "sympy_verify"),
            ("fangbridge-z3", "z3_counterexample"),
            ("fangbridge-epistemic", "epistemic_check"),
        ],
        "matematica",
        "A",
        "promoted",
        0.85,
    ),
    # Fase42: ottimizzazione discreta, CP-SAT assente -> potential;
    # B&B stdlib esatto attivo, gap/timeout dichiarati (docs/62).
    (
        "ottimizzazione discreta|knapsack|cp-sat|cpsat|or-tools|"
        "ortools|selezione ottima|sottoinsieme ottimo|budget ram|"
        "gap di ottimalita",
        [
            ("fangbridge-ortools", "ortools_status"),
            ("fangbridge-ortools", "discrete_optimize"),
            ("fangbridge-epistemic", "epistemic_check"),
        ],
        "matematica",
        "A",
        "potential",
        0.8,
    ),
    (
        "geocod|coordinate|latitudine|longitudine|indirizzo|mappa",
        [("fangbridge-geocoding", "geocode")],
        "web",
        "C",
        "promoted",
        0.9,
    ),
    (
        "traduci|traduzione|dizionario|inglese|italiano",
        [("fangbridge-it-en-dict", "fast_translate")],
        "web",
        "C",
        "promoted",
        0.75,
    ),
    (
        "contesto lungo|offload|output enorme|comprimi contesto",
        [
            ("fangbridge-context-offloader", "summarize_offload"),
            ("fangbridge-tokenflux", "tokenflux_compress"),
            ("fangbridge-prompt-pruner", "prune_prompt"),
        ],
        "nicchia",
        "E",
        "promoted",
        0.85,
    ),
    (
        "token|prompt lungo|ottimizza prompt|budget",
        [
            ("fangbridge-prompt-opt", "prompt_token_count"),
            ("fangbridge-optimizer", "optimizer_budget_predict"),
            ("fangbridge-tokenflux", "tokenflux_compress"),
        ],
        "nicchia",
        "E",
        "promoted",
        0.8,
    ),
    (
        "costo zero|gratis|zero.cost|provider free",
        [
            ("fangbridge-zero-cost", "zero_cost_status"),
            ("fangbridge-evo", "evo_token_budget"),
        ],
        "nicchia",
        "E",
        "promoted",
        0.85,
    ),
    (
        "ollama|modello locale|function calling locale",
        [
            ("fangbridge-ollama-functions", "ollama_functions_list"),
            ("fangbridge-optimizer", "optimizer_ram_stats"),
        ],
        "nicchia",
        "E",
        "promoted",
        0.8,
    ),
    (
        "genera mcp|scaffold mcp|nuovo server mcp",
        [("fangbridge-mcp-generator", "mcp_validate")],
        "nicchia",
        "E",
        "promoted",
        0.9,
    ),
    (
        "yagni|semplifica|overengineering|ponytail",
        [("fangbridge-ponytail", "ponytail_review")],
        "nicchia",
        "E",
        "promoted",
        0.85,
    ),
    (
        "governance|pii|grounding|stitch|allucinazioni",
        [("stitch_governance", "stitch_status"), ("fangbridge-stitch", "stitch_rules")],
        "nicchia",
        "E",
        "promoted",
        0.85,
    ),
    (
        "skill connector|attiva skill|skill disponibili",
        [("fangbridge-skill-connector", "skill_connector_status")],
        "nicchia",
        "E",
        "promoted",
        0.8,
    ),
    (
        "metriche|enhancement|queue|regole apprese",
        [
            ("fangbridge-enhancements", "metrics_export"),
            ("fangbridge-evo", "evo_full_stats"),
        ],
        "nicchia",
        "E",
        "promoted",
        0.7,
    ),
    # Connessioni local-host (richiesta operator 2026-12-22, docs/68):
    # azioni rete/device = categoria D, approval_required, gate L1 ask.
    # Sequenza read-only-first; esecuzione scripts/fang-connessioni
    # solo dopo conferma (skill connessioni-local-host).
    (
        "connessioni local-host|avvia connessioni|ripristina connessioni|"
        "tailscale|shizuku|tethering|kde connect|adb|"
        "collega (telefono|tablet|redmi|xiaomi)",
        [
            ("fangbridge-android", "android_devices"),
            ("fangbridge-android", "bluetooth_list"),
        ],
        "privilegiato",
        "D",
        "promoted",
        0.9,
    ),
    (
        "ssh|remoto|host",
        [("claw-ssh", "ssh_health"), ("fangbridge-ssh-remote", "ssh_ls")],
        "privilegiato",
        "D",
        "promoted",
        0.9,
    ),
    (
        "pacchetti|apt|installa",
        [("fangbridge-apt", "apt_list"), ("fangbridge-apt", "apt_search")],
        "privilegiato",
        "D",
        "promoted",
        0.9,
    ),
    (
        "chrome|browser|tab",
        [("fangbridge-chrome-manager", "chrome_status")],
        "privilegiato",
        "D",
        "promoted",
        0.85,
    ),
    (
        "database|sqlite|task|note",
        [("fangbridge-db", "db_status"), ("fangbridge-db", "db_task_list")],
        "privilegiato",
        "D",
        "promoted",
        0.8,
    ),
    (
        "dbus|desktop|servizio sistema",
        [("fangbridge-dbus-bridge", "dbus_property")],
        "privilegiato",
        "D",
        "promoted",
        0.85,
    ),
    (
        "google|gmail|drive|calendar",
        [("fangbridge-google", "drive_list"), ("google_cloud", "google_status")],
        "privilegiato",
        "D",
        "promoted",
        0.9,
    ),
    (
        "pull request|github|pr\\b",
        [("fangbridge-pr-automation", "pr_list")],
        "privilegiato",
        "D",
        "promoted",
        0.85,
    ),
    (
        "telegram|messaggio",
        [("fangbridge-telegram-gateway", "telegram_poll")],
        "privilegiato",
        "D",
        "promoted",
        0.85,
    ),
    (
        "auth|jwt|credenziali|token accesso",
        [("fangbridge_auth", "auth_verify")],
        "privilegiato",
        "D",
        "promoted",
        0.8,
    ),
    (
        "sync|digest|engram sync",
        [
            ("fangbridge_memory_sync", "sync_status"),
            ("fangbridge-engram-sync", "daily_digest"),
        ],
        "privilegiato",
        "D",
        "promoted",
        0.85,
    ),
    (
        "diagnosi|errore|debug|health|sistema",
        [
            ("fangbridge-diag", "fangbridge_diag"),
            ("fangbridge-systemops", "sys_health"),
            ("fangbridge-error-boundary", "error_health"),
        ],
        "coding",
        "A",
        "promoted",
        0.85,
    ),
    (
        "contratto|validazione|payload|schema",
        [
            ("fangbridge-contract", "list_contracts"),
            ("fangbridge-audit", "audit_query"),
        ],
        "coding",
        "A",
        "promoted",
        0.85,
    ),
    (
        "memoria|ricorda|contesto|sessione",
        [
            ("mem-context", "mem_context"),
            ("fangbridge-memory", "memory_check_trigger"),
            ("fangbridge-semantic-cache", "semantic_cache_stats"),
        ],
        "memoria",
        "B",
        "promoted",
        0.85,
    ),
    (
        "wiki|knowledge|conoscenza",
        [
            ("fangbridge_wikillm", "wiki_search"),
            ("fangbridge-engram-knowledge", "load_session"),
        ],
        "memoria",
        "B",
        "promoted",
        0.8,
    ),
    (
        "embedding|similarita|vettori",
        [
            ("fangbridge_embed_wasm", "compare"),
            ("fangbridge-semantic-cache", "semantic_cache_stats"),
        ],
        "memoria",
        "B",
        "promoted",
        0.8,
    ),
    (
        "skill|capacita|strumento",
        [
            ("fangbridge-skill-tracker", "skill_tracker_status"),
            ("fangbridge-epistemic", "epistemic_check"),
        ],
        "coding",
        "A",
        "promoted",
        0.75,
    ),
    (
        "resilienza|timeout|provider|circuit",
        [
            ("fangbridge-circuit-breaker", "breaker_status"),
            ("fangbridge-diag", "fangbridge_diag"),
        ],
        "coding",
        "A",
        "promoted",
        0.85,
    ),
    (
        "codice|indice|repository|review",
        [("fangbridge-code", "code_index"), ("fangbridge-contract", "list_contracts")],
        "coding",
        "A",
        "promoted",
        0.8,
    ),
    (
        "sicurezza|segreti|vulnerabilita|scan",
        [
            ("fangbridge-security-scan", "security_audit"),
            ("fangbridge-audit", "audit_query"),
        ],
        "coding",
        "A",
        "promoted",
        0.85,
    ),
    (
        "log|journal|traccia",
        [
            ("fangbridge-logging", "log_get_recent"),
            ("fangbridge-diag", "fangbridge_diag"),
        ],
        "coding",
        "A",
        "promoted",
        0.8,
    ),
    (
        "rag|documenti locali|cerca nei file",
        [
            ("fangbridge-code", "code_index"),
            ("fangbridge-codebase-map", "codebase_map_generate"),
        ],
        "coding",
        "A",
        "potential",
        0.7,
    ),
    (
        "sandbox|esegui codice isolato",
        [("fangbridge-sandbox", "sandbox_list")],
        "coding",
        "A",
        "promoted",
        0.8,
    ),
    (
        "hotreload|riavvia server mcp|stato os|export config",
        [
            ("fangbridge-hotreload", "hotreload_list"),
            ("fangbridge-os", "os_network_status"),
        ],
        "privilegiato",
        "D",
        "promoted",
        0.8,
    ),
]


def fang_propose(prompt):
    """Propone sequenze A-E per trigger con confidenza, anti-rumore e fallback.

    Regole: confidenza <0.55 = nessuna attivazione specifica (fallback diag/epistemic);
    potenziali solo segnalati, mai promossi implicitamente; D sempre approval_required;
    metriche proposte in logs/proactive-proposals.jsonl (outcome=proposed; accettazione/esito
    registrati dal chiamante in logs/proactive-outcomes.jsonl con stesso ts/server)."""
    import datetime as _dt
    import re as _re

    p = (prompt or "").lower()
    matches = []
    for pat, items, prof, cat, status, base in TRIGGER_MAP:
        hits = len(_re.findall(pat, p))
        if hits:
            matches.append(
                (min(0.99, base + 0.05 * (hits - 1)), pat, items, prof, cat, status)
            )
    matches.sort(key=lambda m: m[0], reverse=True)
    if matches and matches[0][0] >= 0.55:
        conf, pat, items, profile, cat, status = matches[0]
        seq = [
            {
                "server": sv,
                "tool": t,
                "mode": "privileged-read-only-first" if cat == "D" else "read-only",
                "category": cat,
                "status": status,
            }
            for sv, t in items
        ]
    else:
        conf, profile, cat, status = 0.35, "proattivo", "A", "fallback"
        seq = [
            {
                "server": "fangbridge-diag",
                "tool": "fangbridge_diag",
                "mode": "read-only",
                "category": "A",
                "status": "promoted",
            },
            {
                "server": "fangbridge-epistemic",
                "tool": "epistemic_check",
                "mode": "read-only",
                "category": "A",
                "status": "promoted",
            },
        ]
    alternatives = [
        {
            "profile": m[3],
            "category": m[4],
            "status": m[5],
            "confidence": round(m[0], 2),
            "servers": [x[0] for x in m[2]],
        }
        for m in matches[1:4]
    ]
    out = {
        "approval_required": profile == "privilegiato",
        "profile": profile,
        "category": cat,
        "status": status,
        "confidence": round(conf, 2),
        "sequence": seq,
        "alternatives": alternatives,
        "apply": f"fang-mcp-profile apply {profile}",
        "gate": "L1 deny/ask distruttivi invariato",
        "anti_noise": "soglia 0.55; potenziali solo segnalati; D mai automatico",
        "fallback": "diag+epistemic read-only",
        "full_mode": "agenti possono scrivere; segreti least-privilege",
    }
    try:
        log = os.path.expanduser("~/.deepseek/logs/proactive-proposals.jsonl")
        os.makedirs(os.path.dirname(log), exist_ok=True)
        with open(log, "a") as f:
            f.write(
                json.dumps(
                    {
                        "ts": _dt.datetime.now().isoformat(),
                        "profile": profile,
                        "category": cat,
                        "status": status,
                        "confidence": round(conf, 2),
                        "servers": [x["server"] for x in seq],
                        "outcome": "proposed",
                    }
                )
                + "\n"
            )
        os.chmod(log, 0o600)
    except Exception:
        pass
    return out


def _handle_impl(req):
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)
    # MCP handshake: initialize is required by strict clients (CodeWhale 0.8.60)
    if m == "initialize":
        client_ver = p.get("protocolVersion", "2025-11-25")
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "protocolVersion": client_ver,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "fangbridge-meta-router", "version": "2.5"},
            },
        }
    if m.startswith("notifications/"):
        return None  # notifications get no response
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "fang_call",
                        "description": "Call FangBridge specialists in PARALLEL. Use for: reading emails, checking drive/calendar, searching web, translating, system commands. Describe what you need.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"prompt": {"type": "string"}},
                            "required": ["prompt"],
                        },
                    },
                    {
                        "name": "fang_shadow_decision",
                        "description": "Shadow meta-routing decision: resolve route and pick tools WITHOUT dispatching or caching. Returns decision_id, candidates, gate, destructive, data_class, confidence, outcome=unknown.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"prompt": {"type": "string"}},
                            "required": ["prompt"],
                        },
                    },
                    {
                        "name": "fang_pipe",
                        "description": "SEQUENTIAL pipeline: each server feeds the next. Use for: get emails→translate them, fetch code→review→fix.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "servers": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                                "prompt": {"type": "string"},
                            },
                            "required": ["servers", "prompt"],
                        },
                    },
                    {
                        "name": "fang_debate",
                        "description": "Multi-turn Consensus Voting debate. 6 free providers, 4 quality levels. Auto-degrades. Use for: complex questions, pros/cons analysis, fact-checking, verifying claims.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "prompt": {"type": "string"},
                                "level": {
                                    "type": "integer",
                                    "description": "0=fast, 1=self-critique, 2=debate, 3=full MCV",
                                },
                            },
                            "required": ["prompt"],
                        },
                    },
                    {
                        "name": "fang_help",
                        "description": "Show all FangBridge categories and capabilities (count derived).",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "fang_status",
                        "description": "Health overview: servers, tools, categories count.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "fang_skills",
                        "description": "Manage the skills: list them or activate one explicitly. Auto-activation already happens on every fang_call based on your prompt.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "action": {
                                    "type": "string",
                                    "description": "'list' to show skills, 'activate' to load one",
                                },
                                "skill_name": {
                                    "type": "string",
                                    "description": "Skill name to activate (e.g. 'security-scan')",
                                },
                                "search": {
                                    "type": "string",
                                    "description": "Filter skills by keyword",
                                },
                            },
                        },
                    },
                    {
                        "name": "fang_health",
                        "description": "Server health report: success rates, health scores (healthy/degraded/failing), latency percentiles p50/p95/p99. Use when a server seems slow or errors appear.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "server": {
                                    "type": "string",
                                    "description": "Optional: health for a single server only",
                                }
                            },
                        },
                    },
                    {
                        "name": "fang_errors",
                        "description": "Error registry: all MCP errors logged with root-cause analysis and suggested fixes. Use when something failed or to check system error history.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "limit": {
                                    "type": "integer",
                                    "description": "Max errors to analyze (default 20)",
                                }
                            },
                        },
                    },
                    {
                        "name": "fang_recursive",
                        "description": "Recursive task decomposition loop via free gateway providers. Decomposes a task into subtasks, executes them in parallel, synthesizes a final answer. Use for: analysis of documents/configs, multi-step research, comparing approaches. €0.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "task": {
                                    "type": "string",
                                    "description": "The task to decompose and execute",
                                },
                                "context": {
                                    "type": "string",
                                    "description": "Optional: background material (config, docs, text) to analyze",
                                },
                                "max_depth": {
                                    "type": "integer",
                                    "description": "Deprecated alias of max_subtasks (fan-out cap, not recursion)",
                                },
                                "max_subtasks": {"type": "integer", "minimum": 1, "maximum": 3},
                                "max_calls": {"type": "integer", "minimum": 2, "maximum": 7},
                                "deadline_s": {"type": "number", "minimum": 1, "maximum": 600},
                            },
                            "required": ["task"],
                        },
                    },
                    {
                        "name": "fang_orch",
                        "description": "Dispatch a tool to the integrated orchestrator layer: agent-bridge, skill-orch, sentinel, predictive, autonomous-executor, pipelines, planner, distillation, marag, session, self-healing, cross, decision, orchestrator, cli-orchestrator, orchestrator-manager, sequential, agent-spawner. Pass server + tool + args.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "server": {"type": "string"},
                                "tool": {"type": "string"},
                                "args": {"type": "object"},
                                "timeout_s": {"type": "number", "minimum": 1, "maximum": 600},
                            },
                            "required": ["server", "tool"],
                        },
                    },
                    {
                        "name": "fang_auto_orchestrate",
                        "description": "Run all autonomous tasks in priority order (health, debug, audit, compact, fix, learn, distill, debate). 0 token cost.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "fang_servers",
                        "description": "Paginated discovery of specialists in the router registry (name + tools), filterable by query/category/risk. Counts derived from registry, never hardcoded.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "query": {
                                    "type": "string",
                                    "description": "Filter: server name, tool name or description",
                                },
                                "category": {
                                    "type": "string",
                                    "description": "Filter by category/tool prefix",
                                },
                                "risk": {
                                    "type": "string",
                                    "description": "Filter by risk class",
                                },
                                "offset": {
                                    "type": "integer",
                                    "description": "Pagination offset (default 0)",
                                },
                                "limit": {
                                    "type": "integer",
                                    "description": "Page size (default 20)",
                                },
                            },
                        },
                    },
                    {
                        "name": "fang_propose",
                        "description": "Propose promoted A/B FangBridge sequence by trigger (diag/contract/memory/skill/resilience/code), read-only, with profile to apply.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"prompt": {"type": "string"}},
                            "required": ["prompt"],
                        },
                    },
                    {
                        "name": "fang_llm",
                        "description": "Free-first LLM answer with automatic fallback: Ollama local (0euro) -> gateway free -> pollinations. Returns answer + provider + fallback chain. Use to get a zero-cost answer for simple/medium tasks.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "prompt": {"type": "string"},
                                "model": {
                                    "type": "string",
                                    "description": "Optional Ollama model override",
                                },
                            },
                            "required": ["prompt"],
                        },
                    },
                ]
            },
        }
    if m == "tools/call":
        tool = p.get("name", "")
        args = p.get("arguments", {})
        try:
            if tool == "fang_call":
                result = fang_call(args.get("prompt", ""))
            elif tool == "fang_shadow_decision":
                result = fang_shadow_decision(args.get("prompt", ""))
            elif tool == "fang_pipe":
                result = fang_pipe(args.get("servers", []), args.get("prompt", ""))
            elif tool == "fang_debate":
                result = fang_debate(args.get("prompt", ""), args.get("level", 2))
            elif tool == "fang_help":
                result = fang_help()
            elif tool == "fang_status":
                result = fang_status()
            elif tool == "fang_skills":
                result = fang_skills(
                    args.get("action", "list"),
                    args.get("skill_name", ""),
                    args.get("search", ""),
                )
            elif tool == "fang_health":
                result = fang_health_report(args.get("server"))
            elif tool == "fang_errors":
                result = fang_errors(args.get("limit", 20))
            elif tool == "fang_recursive":
                result = fang_recursive(
                    args.get("task", ""),
                    args.get("max_depth", 2),
                    args.get("context", ""),
                    max_subtasks=args.get("max_subtasks"),
                    max_calls=args.get("max_calls"),
                    deadline_s=args.get("deadline_s", 120.0),
                )
            elif tool == "fang_orch":
                result = fang_orch(
                    args.get("server", ""), args.get("tool", ""), args.get("args"),
                    timeout_s=args.get("timeout_s", 120.0),
                )
            elif tool == "fang_auto_orchestrate":
                result = fang_auto_orchestrate()
            elif tool == "fang_servers":
                result = fang_servers(
                    args.get("query", ""),
                    args.get("category"),
                    args.get("risk"),
                    int(args.get("offset", 0)),
                    int(args.get("limit", 20)),
                )
            elif tool == "fang_propose":
                result = fang_propose(args.get("prompt", ""))
            elif tool == "fang_llm":
                result = fang_llm(
                    args.get("prompt", ""), args.get("complexity"), args.get("model")
                )
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": rid,
                    "error": {"code": -32601, "message": f"Unknown tool: {tool}"},
                }
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(result, ensure_ascii=False, default=str),
                        }
                    ]
                },
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"error": str(e)[:200]}, ensure_ascii=False
                            ),
                        }
                    ]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


try:
    from fang_metrics import timed as _fang_timed
except Exception:
    _fang_timed = None


def handle(req):
    return (
        _fang_timed("fangbridge-meta-router", _handle_impl, req)
        if _fang_timed
        else _handle_impl(req)
    )


if __name__ == "__main__":
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            resp = handle(json.loads(line.strip()))
            if resp is None:
                continue  # notifications: no response
            print(json.dumps(resp, ensure_ascii=False, default=str), flush=True)
        except Exception:
            print(
                json.dumps({"jsonrpc": "2.0", "id": 0, "error": {"code": -32700}}),
                flush=True,
            )
