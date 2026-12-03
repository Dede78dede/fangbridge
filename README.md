# FangBridge — AI Agent Operating System per CodeWhale

**138 specialisti · 480 tool · 26 provider LLM gratuiti · Meta-Router 12 tool · €0**

FangBridge estende CodeWhale (ex DeepSeek-TUI) in una piattaforma agente
completa: email, controllo telefono, code review, ricerca web, matematica
simbolica, RAG locale, decision engine e orchestrazione multi-server —
tutto a costo zero via provider gratuiti.

---

## Architettura (accesso a 2 livelli)

CodeWhale connette **9 server MCP core** (infrastruttura, sempre attivi).
I **138 specialisti** vivono nel registry del meta-router e vengono invocati
**on-demand come subprocess** — non vanno mai abilitati come MCP diretti.

```
┌──────────────────────────────────────────────────────┐
│  CodeWhale (TUI) — 9 server MCP core connessi        │
│  meta-router · llm-gateway · Engram · sys-core       │
│  codebase-memory · credentials · autonomy            │
│  metaorch · claw-dbus                                │
├──────────────────────────────────────────────────────┤
│  Meta-Router — 12 tool, 18 categorie                 │
│  fang_call (auto-route) · fang_pipe (catene)         │
│  fang_orch (orchestratore) · fang_servers (discovery)│
│  fang_debate · fang_recursive · fang_skills          │
│  fang_health · fang_errors · fang_status · fang_help │
├──────────────────────────────────────────────────────┤
│  LLM Gateway — 31 provider (26 free)                 │
│  CMA-ES routing · TokenFlux · json-repair            │
├──────────────────────────────────────────────────────┤
│  138 specialisti (480 tool) via meta-router          │
│  Android · Google · SymPy · RAG · CodeGraph          │
│  web-utils · decision · MCV debate · sentinel        │
└──────────────────────────────────────────────────────┘
```

### Regola MCP (importante)

In `~/.deepseek/mcp.json` si abilitano **solo i 9 core**. Gli specialisti si
raggiungono via `fang_call` / `fang_pipe` / `fang_orch` / `fang_servers`.
Abilitarli come MCP diretti satura gli slot di sessione
(`MCP session slot unavailable`) e butta giù anche i server sani: ogni server
connesso è un processo residente (~20-40 MB).

## Struttura

- `mcp-servers/` — server/tool Python (stdin JSON-RPC MCP)
- `hooks/` — hook CodeWhale: `message_submit` (steering), `health_refresh`
  (health reale a fine turno)
- `src/[redacted]/` — modulo MCV (debate multi-agente)
- `automations/` — script di avvio servizi
- `docs/` — documentazione di progetto e architettura

## Installazione

```bash
# 1. Requisiti (Ubuntu)
sudo apt install python3 adb kdeconnect scrcpy syncthing

# 2. Dipendenze Python
pip install --break-system-packages sympy ddgs chromadb

# 3. Configurazione
#    Copia mcp-servers/ in ~/.deepseek/mcp-servers/
#    Registra i server in ~/.deepseek/mcp.json (solo i 9 core abilitati)
#    Configura ~/.codewhale/config.toml con gli hook message_submit + health_refresh

# 4. Segreti — genera ~/.deepseek/secrets.env dalle tue chiavi esistenti
#    (il file è in .gitignore, mai nel repository)
python3 mcp-servers/build_secrets.py
#    I server core caricano i segreti automaticamente a ogni avvio
#    (import [redacted]_secrets). Template: secrets.env.example

# 5. Avvio servizi
bash automations/phone_chat_start.sh       # API + ngrok (chat telefono)
```

## Test

```bash
python3 mcp-servers/test_[redacted].py      # suite completa (12 check)
python3 mcp-servers/preflight_[redacted].py # controllo pre-sessione
```

## Sicurezza

- Nessuna chiave nel repository: i segreti vivono in `~/.deepseek/secrets.env`
  (chmod 600), caricati automaticamente a ogni avvio da `[redacted]_secrets.py`
- `sudo_unlock` riscalda la cache sudo (~15 min) senza password hardcoded
- Tool distruttivi segnalati dal Meta-Router prima dell'esecuzione

## Documentazione

Vedi `docs/` per: code review, playbook operativo, architettura MCP a 2 livelli,
analisi multi-livello, valutazione progetti esterni.
