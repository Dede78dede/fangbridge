# FangBridge — Architettura MCP (CodeWhale)

> Ultimo aggiornamento: 2026-12-03 · stato verificato su N4200 / 3.3 GB RAM

## Principio

Due livelli di accesso separati:

1. **Core MCP (9 server, sempre connessi)** — infrastruttura leggera.
2. **Specialisti (138, via meta-router)** — invocati on-demand come subprocess.

## Server core abilitati (`~/.deepseek/mcp.json`)

| Server | Ruolo | Tool |
|---|---|---|
| meta-router | routing + orchestrazione | 12 (fang_*) |
| llm-gateway | gateway multi-provider | 6 |
| Engram | memoria cross-sessione | 7 |
| sys-core | sistema (info, processi, rete) | 8 |
| codebase-memory | knowledge graph del codice | 8 |
| credentials | vault AES-256-GCM | 5 |
| autonomy | policy/plan autonomia | 2 |
| metaorch | statistiche agenti | 3 |
| claw-dbus | bridge D-Bus | 3 |

## Meta-Router — 12 tool

`fang_call` (routing automatico, 18 categorie) · `fang_pipe` (catene sequenziali)
· `fang_orch` (dispatch verso 20 moduli orchestratore) · `fang_servers`
(discovery dei 138 specialisti, filtrabile) · `fang_debate` · `fang_recursive`
· `fang_skills` · `fang_health` · `fang_errors` · `fang_status` · `fang_help`
· `fang_auto_orchestrate`.

## Perché NON abilitare gli specialisti come MCP

- **Session slot limitati**: con ~30 server il manager MCP risponde
  `MCP session slot unavailable` e la cascata butta giù anche i server sani.
- **RAM residente**: ogni server MCP connesso è un processo ~20-40 MB;
  30 server ≈ 1 GB in più su 3.3 GB → rischio freeze (il problema originale).
- **Avvio lento**: server `npx` (chrome-devtools ~12 s) intasano la coda.

I 138 specialisti vengono lanciati dal meta-router come subprocess, usati e
chiusi: nessuno slot MCP, nessuna RAM residente, nessun avvio anticipato.

## Come raggiungere uno specialista

```text
fang_call("traduci in inglese ...")      → routing automatico (categoria translate)
fang_pipe(["email","translate"], ...)    → catena esplicita server→server
fang_servers(query="web")                → discovery per nome/tool/descrizione
fang_orch(server="sentinel", tool="sentinel_scan") → strato orchestratore
```

## Hook CodeWhale (`~/.codewhale/config.toml`)

- `message_submit` — steering: intenti, regole P0/P1, memoria, traduzione (inline).
- `tool_call_before` — gate su `exec_shell` (sicurezza).
- `turn_end` — telemetria + `health_refresh` (health reale dei 9 core).
- `on_error` — registrazione errori.
- `subagent_spawn` / `subagent_complete` — tracciamento sub-agenti.

## Vincoli hardware (N4200 / 3.3 GB, no GPU)

- Vietati: Docker, Playwright, Chromium, torch, SageMath, Lean.
- zram attivo (1.7 GB, priorità 100) davanti allo swap su disco.
- `reasoning_effort = medium`, animazioni off, diff minimale.

## Segreti

Nessuna chiave nel repository. I segreti vivono in `~/.deepseek/secrets.env`
(chmod 600) e sono caricati a runtime da `[redacted]_secrets.py`.
`.gitignore` esclude: `secrets.env`, `.env*`, `*.key`, `*.token`, `data/`,
`*.db`, `*.log`, `*.jsonl`, `meta_registry.json`, `server_health.json`.
