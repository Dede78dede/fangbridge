# FangBridge — AI Agent Operating System per CodeWhale

**139+ server MCP · 480 tool · 26 provider LLM gratuiti · Meta-Router · €0**

FangBridge estende CodeWhale (ex DeepSeek-TUI) in una piattaforma agente
completa: email, controllo telefono, code review, ricerca web, matematica
simbolica, RAG locale, decision engine e orchestrazione multi-server —
tutto a costo zero via provider gratuiti.

---

## Architettura

```
┌─────────────────────────────────────────────────┐
│              CodeWhale (TUI)                    │
│   connette 3 server MCP: gateway + meta-router  │
├─────────────────────────────────────────────────┤
│  Meta-Router (#133) — 9 tool, 17 categorie      │
│  fang_call · fang_pipe · fang_debate            │
│  fang_skills · fang_health · fang_help          │
│  fang_status · fang_errors · fang_recursive     │
├─────────────────────────────────────────────────┤
│  LLM Gateway — 31 provider (26 free)            │
│  CMA-ES routing · TokenFlux · json-repair       │
├──────────┬──────────┬──────────┬────────────────┤
│ 140+ server specializzati (480 tool)            │
│ Android · Google · SymPy · RAG · CodeGraph      │
│ web-utils · decision engine · MCV debate        │
└─────────────────────────────────────────────────┘
```

## Struttura

- `mcp-servers/` — 184 server/tool Python (stdin JSON-RPC MCP)
- `hooks/` — hook `message_submit` per il Fix A (intenti iniettati nel messaggio)
- `src/fangbridge/` — modulo MCV (debate multi-agente)
- `automations/` — script di avvio servizi
- `docs/` — analisi e documentazione di progetto

## Installazione

```bash
# 1. Requisiti (Ubuntu)
sudo apt install python3 adb kdeconnect scrcpy syncthing

# 2. Dipendenze Python
pip install --break-system-packages sympy ddgs chromadb

# 3. Configurazione
#    Copia mcp-servers/ in ~/.deepseek/mcp-servers/
#    Registra i server in ~/.deepseek/mcp.json
#    Configura ~/.codewhale/config.toml con l'hook message_submit

# 4. Segreti — genera ~/.deepseek/secrets.env dalle tue chiavi esistenti
#    (il file è in .gitignore, mai nel repository)
python3 mcp-servers/build_secrets.py
#    I server core caricano i segreti automaticamente a ogni avvio
#    (import fangbridge_secrets). Template: secrets.env.example

# 5. Avvio servizi
bash automations/phone_chat_start.sh       # API + ngrok (chat telefono)
```

## Test

```bash
python3 mcp-servers/test_fangbridge.py      # suite completa (12 check)
python3 mcp-servers/preflight_fangbridge.py # controllo pre-sessione
```

## Sicurezza

- Nessuna chiave nel repository: i segreti vivono in `~/.deepseek/secrets.env`
  (chmod 600), caricati automaticamente a ogni avvio da `fangbridge_secrets.py`
- `sudo_unlock` riscalda la cache sudo (~15 min) senza password hardcoded
- Tool distruttivi segnalati dal Meta-Router prima dell'esecuzione

## Documentazione

Vedi `docs/` per: code review, playbook operativo, analisi multi-livello,
valutazione progetti esterni.
