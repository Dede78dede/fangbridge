#!/usr/bin/env python3
"""
FangBridge Precompute — Fix A: esegue intenzioni ECONOMICHE sul messaggio utente
e scrive i risultati pronti per l'iniezione nel briefing.
Eseguito dal pre-turn hook. Zero LLM calls, zero rete, <300ms.

Intenzioni pre-computate (locali, sicure, read-only):
  - Classificazione intento (keyword, istantanea)
  - Ricerca memoria (memory.db, locale)
  - Health summary (server che falliscono)
  - Errori recenti (errors.jsonl)
  - Traduzione IT-EN (dizionario locale, istantanea)

NON pre-computate (privacy/latenza/effetti):
  - Email, Drive, SMS, web search, LLM generation

Output: ~/.deepseek/data/fangbridge_precomputed.json
"""
import json, os, sys, subprocess, re, time

OUT = os.path.expanduser("~/.deepseek/data/fangbridge_precomputed.json")
META_ROUTER = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_meta_router.py")
HEALTH = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_health.py")

# ═══ INTENT CLASSIFICATION (keyword, istantanea) ═══
CATEGORIES = {
    "email": ["email", "gmail", "mail", "posta", "messaggio", "inbox"],
    "drive": ["drive", "file", "document", "archivio", "cartella"],
    "calendar": ["calendar", "event", "riunione", "calendario"],
    "code": ["code", "python", "bug", "review", "git", "codice", "funzione"],
    "security": ["security", "vuln", "audit", "sicurezza", "password"],
    "memory": ["ricorda", "memoria", "remember", "memory", "engram"],
    "system": ["install", "apt", "docker", "shell", "installa", "comando"],
    "web": ["search", "cerca", "ricerca", "browser", "web"],
    "translate": ["traduci", "translate", "inglese", "english", "italiano"],
    "phone": ["telefono", "sms", "phone", "bluetooth", "notifiche"],
    "decide": ["decidi", "scegli", "classifica", "valuta", "giudica", "decide"],
    "debate": ["debate", "dibatti", "analizza", "verifica", "fact-check", "pro/contro"],
}

def classify_intent(msg: str) -> list:
    m = msg.lower()
    hits = [cat for cat, kws in CATEGORIES.items() if any(k in m for k in kws)]
    return hits

# ═══ MEMORY SEARCH (locale) ═══
def search_memory(query: str, limit: int = 3) -> list:
    """Search memory.db for relevant entries. Fast, local."""
    try:
        mem_server = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_memory.py")
        if not os.path.exists(mem_server):
            return []
        params = {"name": "memory_retrieve", "arguments": {"query": query[:120]}}
        payload = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":params})
        r = subprocess.run(["python3", mem_server], input=payload+"\n",
                          capture_output=True, text=True, timeout=5)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    text = resp["result"]["content"][0]["text"]
                    data = json.loads(text) if isinstance(text, str) else text
                    if isinstance(data, list):
                        return [str(d)[:150] for d in data[:limit]]
                    if isinstance(data, dict):
                        return [str(v)[:150] for v in list(data.values())[:limit]]
            except: pass
    except: pass
    return []

# ═══ HEALTH SUMMARY (locale) ═══
def health_summary() -> dict:
    """Which servers are failing/degraded. Fast local read."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("health", HEALTH)
        h = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(h)
        all_health = h.get_all_health()
        failing = [name for name, d in all_health.items() if d["status"] == "failing"]
        degraded = [name for name, d in all_health.items() if d["status"] == "degraded"]
        return {"failing": failing[:5], "degraded": degraded[:5]}
    except: pass
    return {"failing": [], "degraded": []}

# ═══ RECENT ERRORS (locale) ═══
def recent_errors(limit: int = 3) -> list:
    """Recent errors from errors.jsonl. Fast local read."""
    try:
        path = os.path.expanduser("~/.deepseek/logs/errors.jsonl")
        with open(path) as f:
            lines = [json.loads(l) for l in f if l.strip()]
        return [{"server": e.get("server"), "category": e.get("category"),
                 "fix": e.get("suggested_fix", "")[:80]} for e in lines[-limit:]]
    except: return []

# ═══ TRANSLATION (dizionario locale, istantanea) ═══
def detect_translation(msg: str) -> dict:
    """If the message asks to translate, provide the local dict answer."""
    m = msg.lower()
    if not any(k in m for k in ["traduci", "translate"]):
        return {}
    # Extract the text to translate (after the keyword)
    import re
    match = re.search(r"(?:traduci|translate)\s+(?:in\s+inglese|in\s+english|in\s+italiano)?\s*:?\s*(.+)", m)
    text = match.group(1).strip() if match else ""
    # Quick local dict lookup via it-en-dict server
    if text:
        try:
            dict_server = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_it_en_dict.py")
            params = {"name": "fast_translate", "arguments": {"text": text}}
            payload = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":params})
            r = subprocess.run(["python3", dict_server], input=payload+"\n",
                              capture_output=True, text=True, timeout=5)
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        t = resp["result"]["content"][0]["text"]
                        return {"translation": json.loads(t) if isinstance(t, str) else t}
                except: pass
        except: pass
    return {"translation_hint": text[:80] if text else "nessun testo estratto"}

# ═══ MAIN ═══
def precompute(msg: str) -> dict:
    import threading
    t0 = time.time()
    intents = classify_intent(msg)
    
    result = {"intents": intents, "memory": [], "health": {}, "errors": [],
              "translation": {}, "elapsed_ms": 0}
    
    if not intents:
        result["elapsed_ms"] = round((time.time() - t0) * 1000)
        return result
    
    # Run slow parts in parallel
    def do_memory(): result["memory"] = search_memory(msg)
    def do_health(): result["health"] = health_summary()
    def do_errors(): result["errors"] = recent_errors()
    
    threads = [
        threading.Thread(target=do_memory),
        threading.Thread(target=do_health),
        threading.Thread(target=do_errors),
    ]
    for t in threads: t.start()
    for t in threads: t.join(timeout=3)
    
    if "translate" in intents:
        result["translation"] = detect_translation(msg)
    
    result["elapsed_ms"] = round((time.time() - t0) * 1000)
    return result

if __name__ == "__main__":
    msg = sys.argv[1] if len(sys.argv) > 1 else ""
    if not msg or len(msg) < 3:
        print("skip: messaggio troppo corto")
        sys.exit(0)
    result = precompute(msg)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(result, f, ensure_ascii=False)
    print(f"[precompute] intents={result['intents']} memory={len(result['memory'])} "
          f"health={len(result['health'].get('failing',[]))} failing "
          f"errors={len(result['errors'])} in {result['elapsed_ms']}ms")
