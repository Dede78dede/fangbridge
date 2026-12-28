# 78 — Fase 58 micro2 C0: baseline

Data: 2026-12-23. Esecutore engineering (CodeWhale). Scope micro: baseline
aggregata sola-lettura + doc. Nessun commit, nessun C1/smoke/push.

## Metodo

`scripts/fang-fase58-baseline` (stdlib, offline, sola lettura) emette SOLO
aggregati — nessun contenuto di prompt, nessun valore segreto. Fonti:
`mcp-profiles/*.json`, `logs/free-pool-contract-ledger.sqlite3`,
`logs/gateway-router-metrics.jsonl`, `data/gateway_usage.json`,
`logs/manutenzione-daily.jsonl`, `logs/proactive-proposals.jsonl`,
`~/.codewhale/sessions/.late-usage/*.json`. Test offline 3/3, ruff pulito.

## Profili MCP (server per profilo)

coding 24 · privilegiato 19 · nicchia 14 · proattivo 12 · web 9 · core 7 ·
memoria 7 · matematica 6 · core-lite 3 · telefono 2 · sperimentale 0.

## Ledger free-pool

chiamate=23 (success=20, error=3), breaker_aperti=0.
Alias: maintenance=17, web=3, public-second-opinion=3.
Provider: groq=11, cloudflare=6, openrouter-free=3, context7=3.

## Gateway

- Router/metrics: eventi=55 (llm-gateway=31, meta-router=24), ok=55/55.
  tool: fang_propose=23, llm_gateway_call=16, llm_gateway_status=11,
  llm_gateway_free_status=4, fang_status=1.
- Latenza llm_gateway_call (ms): min 379.8 / p50 1880.3 / p95 10467.4 /
  max 10467.4 (n=16).
- Usage totali: pollinations=67, github-models=41, gpt4free=40, ollama_free=37,
  nvidia=31, groq=23, huggingface=16, deepseek=15, cohere=10, gemini=7,
  cloudflare=4, phi4=3, bluesminds=3, altri=0 (cerebras/mistral/kimi/siliconflow).
- Manutenzione daily: 54 righe, 4 run, esiti ok=21 / dry-run=21 / saltato=4 / ?=8,
  ts 2026-12-22T03:52:57..14:24:15.
- Trigger/meta-router: 50 proposte (promoted=33, fallback=11, potential=3, ?=3).

## Baseline token

Nota dichiarata: **~19k/budget** (decisione, NON misurata dallo script — lo
script emette solo aggregati, non il proprio costo token).

## Timeout / outcome gap

`.late-usage` record=1575, `outcome_unknown`=78 (5.0%) — turni senza outcome
osservato (reason `request_outcome_unknown`). Coverage: reported=1494,
missing=69, rejected=2, not_dispatched=10. Token/turno (n=1575): input
p50=80.8k / p95=416.4k, output p50=588 / p95=3193, cache_miss p50=1441
(n=1494). Provider: deepseek=1567, openrouter=5, ollama=2, zai=1.

## Limiti epistemici

- Solo aggregati: nessuna inferenza sui singoli prompt/risposte, nessun
  contenuto segreto letto o emesso.
- Finestra osservativa corta e disomogenea: 55 eventi gateway, 23 chiamate
  free-pool, 4 run manutenzione; i totali `gateway_usage` coprono provider
  senza dimensione temporale.
- Gap outcome 5%: la baseline sul costo/outcome reale per turno è censurata
  da 78 record senza outcome; latenza e token sono quindi lower-bound parziali.
- La nota 19k/budget è input dichiarato, non verificabile con le fonti lette.
