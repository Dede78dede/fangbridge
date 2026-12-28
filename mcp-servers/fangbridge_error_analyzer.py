#!/usr/bin/env python3
"""FangBridge Error Analyzer — root-cause classification + shared error registry.
Analyzes MCP failures, suggests fixes, logs to errors.jsonl.
"""
import json
import os
import time
from collections import Counter

ERRORS_LOG = os.path.expanduser("~/.deepseek/logs/errors.jsonl")
ANALYSIS_CACHE = os.path.expanduser("~/.deepseek/data/error_analysis.json")

# ═══ ERROR CLASSIFICATION PATTERNS ═══
PATTERNS = [
    # (name, keywords, root_cause, suggested_fix)
    ("TIMEOUT", ["timeout", "timed out"],
     "Server troppo lento o bloccato (attesa I/O, rete, modello in caricamento)",
     "Aumenta il timeout della categoria o verifica il carico del processo (Ollama, rete)"),
    ("PROVIDERS_EXHAUSTED", ["exhausted", "all free providers", "provider unavailable"],
     "Tutti i provider gratuiti esauriti (rate-limit per-minuto o burst parallelo)",
     "Attendere il cooldown (minuti) o attivare le 6 slot provider con API key free-credit"),
    ("BAD_URL", ["unknown url type", "no url", "url non valido"],
     "Input non è un URL valido per lo strumento web",
     "Passare un URL completo (https://...) o usare un tool diverso come ddg_search"),
    ("NO_RESULTS", ["no results found"],
     "Nessun risultato trovato — non è un errore funzionale",
     "Riformulare la query o ampliare i termini di ricerca"),
    ("SYNTAX_ERROR", ["syntaxerror", "indentationerror"],
     "Codice del server corrotto — errore di sintassi Python",
     "Esegui py_compile sul file: python3 -m py_compile <server>.py"),
    ("IMPORT_ERROR", ["modulenotfounderror", "no module named"],
     "Dipendenza Python mancante nel server",
     "Installa la dipendenza: pip install --break-system-packages <modulo>"),
    ("CONNECTION_REFUSED", ["connection refused", "connect refused", "errno 111"],
     "Server crash o porta occupata da altro processo",
     "Riavvia il server. Controlla porta: ss -tlnp | grep <porta>"),
    ("EMPTY_RESPONSE", ["empty response", "empty stdout"],
     "Server senza tool o risposta MCP non valida (protocollo errato)",
     "Verifica tools/list del server. Potrebbe non essere un MCP server (script utility)"),
    ("NOT_REGISTERED", ["not in registry", "not registered"],
     "Server non presente nel registry del Meta-Router",
     "Esegui discovery: fang_call('registra nuovi server') o discovery_register_all"),
    ("NAME_ERROR", ["nameerror"],
     "Bug di variabile nel codice del server (nome non definito)",
     "Controlla la riga segnalata nel traceback e correggi il riferimento"),
    ("MEMORY_ERROR", ["memoryerror", "killed", "out of memory"],
     "RAM insufficiente — il processo è stato terminato dal kernel",
     "Chiudi processi pesanti o riduci il carico (free -m per verificare)"),
    ("AUTH_ERROR", ["401", "403", "unauthorized", "oauth", "authentication", "permission denied"],
     "Autenticazione fallita o permessi insufficienti",
     "Riautentica: per Google serve nuovo OAuth; per file controlla i permessi"),
    ("FILE_NOT_FOUND", ["filenotfounderror", "no such file"],
     "File o percorso non esistente",
     "Verifica che il file esista e il percorso sia corretto"),
    ("PORT_IN_USE", ["address already in use", "errno 98"],
     "Porta occupata da un altro processo",
     "Trova e chiudi il processo: lsof -ti :<porta> | xargs kill"),
    ("STDIN_HANG", ["stdin", "eof", "waiting"],
     "Server in attesa di input che non arriva (deadlock stdin)",
     "Il server non gestisce il protocollo MCP a linee. Verifica il loop di lettura stdin"),
]

def analyze_error(error_text: str) -> dict:
    """Classify an error string into category + root cause + fix."""
    e = (error_text or "").lower()

    for name, keywords, root_cause, fix in PATTERNS:
        if any(kw in e for kw in keywords):
            return {
                "category": name,
                "root_cause": root_cause,
                "suggested_fix": fix,
                "error_preview": error_text[:150]
            }

    return {
        "category": "UNKNOWN",
        "root_cause": "Errore non riconosciuto — analisi manuale necessaria",
        "suggested_fix": "Esamina il traceback completo per identificare la causa",
        "error_preview": error_text[:150]
    }

# ═══ ERROR LOGGING ═══

def log_error(server: str, tool: str, error_text: str, latency_ms: float = 0) -> dict:
    """Analyze + log an error to errors.jsonl."""
    analysis = analyze_error(error_text)

    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "server": server,
        "tool": tool,
        "error": error_text[:500],
        "category": analysis["category"],
        "root_cause": analysis["root_cause"],
        "suggested_fix": analysis["suggested_fix"],
        "latency_ms": latency_ms
    }

    os.makedirs(os.path.dirname(ERRORS_LOG), exist_ok=True)
    with open(ERRORS_LOG, "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return entry

def _load_errors(limit: int = 200) -> list:
    try:
        with open(ERRORS_LOG) as f:
            lines = [json.loads(l) for l in f if l.strip()]
        return lines[-limit:]
    except Exception:
        return []

def error_report(limit: int = 20) -> dict:
    """Aggregate error report: by category, by server, recent errors."""
    errors = _load_errors(limit)

    by_category = Counter(e.get("category", "UNKNOWN") for e in errors)
    by_server = Counter(e.get("server", "?") for e in errors)

    # Suggested fixes aggregated
    fixes = {}
    for e in errors:
        cat = e.get("category")
        if cat not in fixes:
            fixes[cat] = e.get("suggested_fix", "")

    return {
        "total_logged": len(errors),
        "by_category": dict(by_category.most_common(10)),
        "by_server": dict(by_server.most_common(10)),
        "fixes_by_category": fixes,
        "recent": errors[-5:] if errors else []
    }

def analyze_failure(server: str, tool: str, error_text: str, latency_ms: float = 0) -> dict:
    """Full pipeline: analyze + log + return structured result."""
    return log_error(server, tool, error_text, latency_ms)

if __name__ == "__main__":
    # Self-test with sample errors
    samples = [
        ("test-server", "Timeout (10s)", 10000),
        ("test-server", "ModuleNotFoundError: No module named 'requests'", 50),
        ("test-server", "Connection refused", 5),
        ("test-server", "SyntaxError: invalid syntax at line 42", 100),
    ]
    for server, err, lat in samples:
        result = analyze_failure(server, "tools/list", err, lat)
        print(f"{result['category']}: {result['root_cause'][:60]}")
        print(f"  fix: {result['suggested_fix'][:60]}")
    print()
    print(json.dumps(error_report(), ensure_ascii=False, indent=2)[:800])
