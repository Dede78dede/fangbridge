# Fase 23 — F/scarti/residui: tutto integrato o escluso

Data: 2026-12-21. Nessun push. Backup `~/backups-fangbridge/fase23-20261221-184732/`.

## Server residui 50 → 0
Residuo sperimentale iniziale 50 (A23, B6, D3, F18). Test tool reali sicuri (env senza segreti, nessun invio/distruttivo) su A/B; D già decisi Fase21; F revisione duplicazione.

**Promossi 19 nelle config reali** (catalogo `_status=active`, profili, trigger):
- coding +12 (25 totali): codebase-map, logging, mega-health, policy, sandbox, security-scan, snapshot, auto_audit, auto_discovery, rate_limiter, master-index, doc-converter (doc_convert HTML→Markdown verificato).
- web +1 (8): web-utils (web_dedup read-only verificato).
- memoria +3 (7): engram-knowledge, embed_wasm, wikillm.
- privilegiato +3 (19): hotreload, os, export (tool con scrittura/processi restano gate L1/approvazione).
- Contratto coding+memoria+web+privilegiato: **59/59 pass**. Doctor CodeWhale pulito.

**Esclusi 31**, rimossi da profili attivi, catalogo `_status=excluded`, motivi/riattivazione in `docs/REGISTRO-SCARTI.md`: F18 duplicati orchestrazione/router/gateway (a2a, balance-manager, consciousness, debate, dynamic-model, edge-mode, fireforget, hands, hands-proactive, learned-router, metacontroller, openfang-bridge, plugin-mgr, semantic-router, unified, hands_delegate, picoclaw-agent, zeroclaw-gateway) + A/B/D non promossi con evidenza (auto-debug, code-agent internal error, compose, decide errore provider, doctor timeout, playbooks, rag collection vuota, embed_onnx ONNX assente, memory_extractor internal error, wikillm_bridge duplicato, writer, github-backup, telegram_bot). Profilo sperimentale: **0 server**. Residuo server nominato: nessuno; chrome-devtools già eliminato Fase20.

Nota integrità: durante la fase file classifica/csv e memory_tiers risultavano modificati/troncati da processo concorrente (18:45); ripristinati da HEAD, nessuna perdita committata.

## Hook
Registrati in config CodeWhale (7): message_submit, tool_call_before gate, turn_end telemetry, on_error, subagent_spawn, subagent_complete, health_refresh; tutti `continue_on_error=true` (fail-open dichiarato). `hooks/test_hooks.py` rc=0; gate verificato mkfs deny, MCP wipe deny, search allow; latenza ~118 ms/chiamata (5 run 0,59 s). audit_log.py è libreria del gate. Legacy `pre-turn.sh`/`post-turn.sh` non registrati: esclusi, registrati negli scarti.

## Demoni/timer
Attivi solo Engram (health, 13,3 MB) e idle (9,0 MB) come deciso. Bridge/websocket/batch/OpenFang/gateway spenti riattivabili. Timer oneshot (cache-warmer, hands, health, jules, log-analyzer, provider-health, quota-optimizer, rule-learner, self-healing, sentinel, vacuum): ultimo esito success, CPU trascurabile, integrati come automazioni fuori sessione con metriche `fang-daemon-metrics`. Timer not-found gemini/switch/sync: esclusi, nessuna unit. Nessuna unit failed.

## Script
`~/bin` 9 helper integrati e smoke-verificati: fang-daemon-metrics, fang-gateway-metrics, fang-mcp-contract-test, fang-mcp-profile, fang-mcp-run, fang-memory-search, fang-proactive-metrics, fang-secrets, openfang-search. `scripts/` repo 40 voci: utility manuali/test/mutazione/benchmark non collegate a config CodeWhale; escluse dall'integrazione proattiva e registrate qui, restano eseguibili manualmente; idle_detector.py è il demone idle attivo, batch_processor.py spento con batch.

## Trigger meta-router
Copertura finale promossi A–E: potential di wiki/embedding/sicurezza/log/sandbox promossi a promoted dopo test; nuovi trigger mappa/policy/snapshot e hotreload/os (D con approvazione); trigger roma rimosso (escluso). Test payload: hotreload→privilegiato+approval, sandbox→coding/sandbox, sicurezza/log/wiki/embedding promoted; debate/openfang/roma→fallback diag+epistemic, F/G mai proposti. Soglia anti-rumore 0.55 e metriche invariati.

## Conteggio finale
Integrati/promossi in questa fase 19; esclusi registrati 31; residuo sperimentale 0; hook registrati 7 integrati + 2 legacy esclusi; demoni attivi 2; script bin 9 integrati, scripts repo utility manuali escluse da proattivo. Nessun push.
