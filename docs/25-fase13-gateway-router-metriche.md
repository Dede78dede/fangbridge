# Fase 13 — Gateway/router con metriche (2026-12-21)

## Analisi
- **llm-gateway** (core MCP, 815 righe): 6 tool (`llm_gateway_call/stream/status/free_status/ranking/rate_stats`), 32 provider dichiarati (27 free), routing/cache/ranking interni. Confine: scelta provider/modello per singola chiamata LLM.
- **fangbridge-meta-router** (core MCP, 1004 righe): 13 tool `fang_*` (call/pipe/debate/help/status/skills/health/errors/recursive/orch/auto_orchestrate/servers/llm), registry 138 server/480 tool/18 categorie. Confine: orchestrazione specialistica multi-server. `fang_llm` duplica in parte il gateway (fallback Ollama→gateway→pollinations).
- Uso reale storico: `routing_decisions.jsonl` fermo al 2026-12-04 (42 eventi), nessun dato costi/token aggregato. Senza metriche fresche, fusione non giustificabile con dati.

## Strumentazione
- `mcp-servers/fang_metrics.py`: wrapper fail-open su `tools/call` di entrambi i server; JSONL `~/.deepseek/logs/gateway-router-metrics.jsonl` (600) con ts, server, tool, provider, modello, latenza, esito, token/costo se noti. Mai prompt o segreti.
- `scripts/fang-gateway-metrics` (+ `~/bin/`): report aggregato per server/tool/provider con conteggi, ok, latenza mediana.
- Bug trovato e corretto in test: wrapper inizialmente dopo il main (`handle not defined`), riposizionato prima dell'entrypoint e riverificato.

## Test reali
- `llm_gateway_status`: online, 32 provider, 919,8 ms.
- `llm_gateway_call` provider deepseek, prompt minimo: risposta OK, modello deepseek-flash, 1926,9 ms, token in/out riportati dal gateway (5/145).
- `fang_status`: 138 server, 480 tool, 18 categorie, 6,2 ms.
- Metriche: 3 eventi registrati, report aggregato corretto, permessi 600.

## Raccomandazione
Tenere entrambi con confini dichiarati: gateway = provider LLM, meta-router = orchestrazione specialistica; `fang_llm` candidato deprecazione se metriche confermano duplicazione. Periodo osservazione 2 settimane di uso TUI reale; criteri fusione: se `fang_llm`/`llm_gateway_call` uno dei due ha uso ~zero o latenza/errori dominanti, si spegne il perdente; token/costo da popolare quando il gateway li espone in modo stabile.
