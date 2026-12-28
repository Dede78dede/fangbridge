# Fase 12 — Memoria unificata read-only da TUI (2026-12-21)

Strumento: `fang-memory-search "<query>" [limite]` (`scripts/fang-memory-search` nel repo, copia `~/bin/`), skill TUI `fang-memory-search` in `~/.deepseek/skills/` (gitignored, locale). Scelta script+skill invece di nuovo MCP core: zero RAM residente, nessun import/scrittura.

Fonti read-only: Engram API locale `127.0.0.1:7437/search`, `~/.deepseek/memory.md`, archivio OpenFang `memories.jsonl` (9.925). Output JSONL tipizzato `{fonte, data, snippet}`, limite per fonte (default 5), snippet 400 char, redazione pattern segreti.

Verifiche query reali: `FangBridge` → risultati Engram + memory.md (~0,9 s); `orchestrator` → 3 risultati openfang-archive con date (~0,5 s); `Kaprekar` → 0 risultati coerente (0 occorrenze in archivio e memory.md, Engram null gestito, rc=0). Checksum archivio invariato prima/dopo (SHA256 OK).

Uso da TUI CodeWhale: chiedere all'agente di eseguire `fang-memory-search "<query>"` o attivare skill omonima.

Git: commit locale `f612288`, scan segreti pulito (solo pattern regex nel codice), nessun push, avanti 1 su origin.
