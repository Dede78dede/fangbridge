#!/usr/bin/env python3
"""
Genera un briefing markdown per il system prompt del TUI.
Eseguito dal pre-turn hook. Output: ~/.deepseek/data/turn_briefing.md
Questo file viene auto-caricato come istruzione di sistema.

v2 — Fix A: aggiunge la sezione FangBridge Tools con trigger per il modello
e una checklist dinamica che istruisce l'uso dei tool MCP per intenzione.
"""
import json, os, time

BRIEFING_MD = os.path.expanduser("~/.deepseek/data/turn_briefing.md")
BRIEFING_JSON = os.path.expanduser("~/.deepseek/data/turn_briefing.json")

# ═══ FIX A — FANGBRIDGE TOOLS SECTION ═══
# Mappa intenzione → tool MCP da usare. Il modello legge questi trigger
# e usa i tool fang_* invece di rispondere a memoria.
FANGBRIDGE_TOOLS = """## FangBridge Tools (usa i tool MCP fang_* per queste richieste)
- **Email/Drive/Calendar** → `fang_call` (es. "leggi le mie email", "cosa c'è su Drive")
- **Telefono/SMS/Bluetooth** → `fang_call` (es. "manda un SMS", "notifiche telefono")
- **Traduzione IT-EN** → `fang_call` (es. "traduci in inglese ...")
- **Ricerca web** → `fang_call` (es. "cerca su internet ...")
- **Analisi complessa / pro-contro / verifica** → `fang_debate` (multi-agente, €0)
- **Matematica / calcolo simbolico** → `fang_call` (sympy_verify/solve/factor: verifica simbolica esatta)
- **Gestione skill (277)** → `fang_skills` (auto-attivate da `fang_call`)
- **Stato server / errori** → `fang_health` + `fang_errors`
- **Pipeline sequenziali** → `fang_pipe` (es. "leggi email e traduci")

Regola: se la richiesta riguarda email, telefono, traduzione, ricerca o
analisi, CHIAMA il tool corrispondente. NON rispondere a memoria.

Regola matematica: NON dichiarare mai un risultato matematico senza averlo
verificato con il tool compute/verify (sympy_verify o math_eval). Se il
verdetto è incerto, riporta l'incertezza invece di indovinare.
"""

# ═══ FIX A — PRECOMPUTED RESULTS SECTION ═══
PRECOMPUTED = os.path.expanduser("~/.deepseek/data/fangbridge_precomputed.json")

def render_precomputed() -> str:
    """Read precomputed results and render a compact section."""
    try:
        with open(PRECOMPUTED) as f:
            pc = json.load(f)
    except:
        return ""
    
    intents = pc.get("intents", [])
    if not intents:
        return ""
    
    lines = ["## FangBridge Precomputed (risultati già pronti)"]
    lines.append(f"- Intenti rilevati: {', '.join(intents)}")
    
    # Memory hits
    memory = pc.get("memory", [])
    if memory:
        lines.append(f"- Memoria: {len(memory)} risultati → {memory[0][:80]}")
    
    # Health
    health = pc.get("health", {})
    failing = health.get("failing", [])
    if failing:
        lines.append(f"- ⚠️ Server failing: {', '.join(failing)}")
    
    # Errors
    errors = pc.get("errors", [])
    if errors:
        last_err = errors[-1]
        lines.append(f"- Ultimo errore: {last_err.get('server')} [{last_err.get('category')}] → {last_err.get('fix','')[:60]}")
    
    # Translation
    trans = pc.get("translation", {})
    if trans.get("translation"):
        lines.append(f"- Traduzione pronta: {str(trans['translation'])[:80]}")
    
    return "\n".join(lines) + "\n"

def generate_md():
    # Read JSON briefing
    try:
        with open(BRIEFING_JSON) as f:
            b = json.load(f)
    except:
        b = {}
    
    # Build markdown
    md = f"""# FangBridge Turn Briefing — {time.strftime('%H:%M:%S')}

## Cache
- Entries: {b.get('cache_status', {}).get('entries', 0)}
- Hit rate: {b.get('cache_status', {}).get('hits', 0)}/{b.get('cache_status', {}).get('hits', 0) + b.get('cache_status', {}).get('misses', 1)}
- Tokens saved: {b.get('cache_status', {}).get('tokens_saved', 0)}

## Skills Detected
- Method: {b.get('skill_detection', {}).get('method', '?')}
- Complexity: **{b.get('skill_detection', {}).get('complexity', 'SIMPLE')}**
- Active: {', '.join(b.get('skill_detection', {}).get('skills_detected', []))}
- Auto-spawn ready: {', '.join(b.get('skill_detection', {}).get('auto_spawn_ready', []))}

## Routing
- Provider: {b.get('routing_decision', {}).get('provider', 'deepseek')}
- Model: {b.get('routing_decision', {}).get('model', 'default')}
- Cost: ${b.get('routing_decision', {}).get('cost', '?')}/M
- Action: {b.get('routing_decision', {}).get('action', '?')}

## Memory
- Priorities: {b.get('memory', {}).get('priorities_active', 0)} active
- Engram: {b.get('engram', {}).get('entries_available', 0)} entries

## Ollama
- Models: {', '.join(b.get('ollama', {}).get('models', ['?']))}

## Sentinel
- Recent errors: {b.get('sentinel', {}).get('last_scan_errors', 0)}

## Gateway
- Providers: {b.get('gateway', {}).get('providers_available', 15)}
- Free remaining today: {b.get('gateway', {}).get('free_remaining', '?')}

{FANGBRIDGE_TOOLS}

{render_precomputed()}
## Checklist
"""
    for item in b.get('llm_checklist', []):
        md += f"- {item}\n"
    
    # Fix A Phase 1 — dynamic checklist: instruct fang tool usage
    md += "- ☐ Se la richiesta è email/telefono/traduzione/ricerca/analisi → CHIAMA il tool fang_* (sezione FangBridge Tools)\n"
    
    with open(BRIEFING_MD, 'w') as f:
        f.write(md)
    
    return md

if __name__ == "__main__":
    print(generate_md())
