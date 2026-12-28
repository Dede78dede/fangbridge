# 108 — Idee integrazioni FangBridge/CodeWhale

Analisi preliminare 2026-12-25, nessuna implementazione. Limiti: local-host
N4200/3,3GB, uso personale standalone operator, token pay/free, INTERNAL/
SECRET non remoti free/trial, core-lite 3 MCP, opt-in/on-demand.

## Stato
Fasi59-81 + Fase82 discoverability: free-pool/router scored shadow,
proxy shadow, skill registry, capability, transcript/compressione,
osservabilita, budget cap50k, P1 Semgrep/SafeDep/DBHub/Playwright/
arXiv/Exa/Firecrawl, catalogo fang-discover 42 voci max3, Engram slim.
Autoanalisi v1: discoverability debole e token eccessivi; Fase82 corregge
in parte, serve prova v2 reale prima nuove promozioni live.

## Idee ordinate valore/costo
1. Eval harness personale task reali: 30-50 task etichettati, baseline
   Pro/Flash/free, token miss/costo/latenza/RAM/outcome; gate promozioni.
2. Cascade verificabile: regole deterministiche -> free public/Flash ->
   verifier test/schema -> Pro solo reject/critical; outcome ledger.
3. Context compiler: clearing tool-result, compressione reversibile,
   checkpoint strutturati, prefix stabile cache, output budget per tool.
4. Discovery unificata catalog/inspect/execute max3, schema diff/hash
   quarantine, trust tiers, niente catalogo completo in contesto.
5. Skill quality gate: dedup 288 skill, descrizioni trigger, body <5k,
   test/eval top3, provenance/hash/permessi, skill pack profili.
6. Memoria a strati: Engram decisioni, transcript FTS5, failure memory,
   docs FTS5; recall budget 800 token, conflict/topic_key, decay review.
7. Hybrid retrieval locale FTS5+sqlite-vec int8 solo se eval batte FTS5;
   embed free public cache, INTERNAL locale/FTS5.
8. Runtime API launcher/dashboard read-only budget/component/doctor,
   loopback, no secondo stato; contract test versione pinnata.
9. Tool sandbox profili: snapshot/allowlist/timeout/env least-privilege,
   egress log, destructive gate operator, rollback.
10. Provider quota planner: quote/rate/reset/health, cache risposte
    public, batch maintenance, stop retry storm, costo ombra free.
11. Code intelligence occasionale: DiffCI backtest, jscpd/markitdown CLI,
    Serena solo refactor se RAM gate rivisto; codebase-memory default.
12. Voice on-demand Kokoro ONNX q8 + STT locale piccolo INTERNAL/
    Groq public; nessun daemon.
13. Backup/restore drill e disaster runbook: config/Engram/ledger/skill
    lockfile, restore sandbox, hash.
14. Self-maintenance daily free: drift/doctor/quota/skill stale/test
    subset, report operator, nessuna auto-modifica live.

## Roadmap gate
A prova v2 + eval baseline. B cascade/context compiler shadow.
C discovery/skill/memory quality. D launcher/dashboard/sandbox.
E retrieval/voice/code occasionali solo gap misurati.
Gate: schema netto non crescente core, RSS residente <=150MB,
token miss/task -20% pari qualita, zero INTERNAL/SECRET remoto,
recall/precision sopra baseline, rollback, operator live/push/spesa.

## Scarti
Gateway enterprise, vector DB residente, Next/Tauri/VSCode ora,
auto-install skill/MCP, browser loggato, DB write generici, proxy
compressione modello, memoria cloud, LLM router sempre attivo,
multi-agent swarm, OTel/Grafana residenti, local LLM grandi.
