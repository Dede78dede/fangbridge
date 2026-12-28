# vNext R4 — Memory/storage e data lifecycle (2026-12-25)

Owner separati per dominio, nessun merge automatico:

- Engram `~/.engram/engram.db`: canonico decisioni/osservazioni cross-session,
  topic_key/revision/review/expiry; core slim search/save.
- Legacy episodic `~/.deepseek/data/memory.db`: MemoryStore/MCP opt-in,
  FTS5/semantic; non canonico decisioni.
- Legacy `~/.deepseek/data/fangbridge.db`: duplicato storico + registry/work;
  audit/read-only fino a gate operator, nessuna nuova scrittura memoria/merge.
- Transcript recall: FTS5 in-memory redatto shadow, nessun transcript reale.
- Docs/state: `config/component-state.json` + `docs/`.
- Failure/outcome: ledger metadata 600 in `~/.local/state/fangbridge`.

Audit read-only 2026-12-25 (solo metadati/conteggi/hash, nessun contenuto):
Engram 688 observations integrity ok; memory.db 3364 memories/995 hash
contenuto unici; fangbridge.db 2021/173; overlap ID 0, overlap hash 87;
tiered_memory quasi vuoto. DB personali mode 664: finding, raccomandato 600;
nessun chmod/migrazione dati reali in R4 senza gate/backup esplicito.

Fix dimostrati:

- `MemoryStore.stats()` leggeva fangbridge.db: ora stesso store, owner/version.
- Decay src marcava deleted per sola eta': ora dry-run default, candidati solo
  vecchi + confidence<0.5 + access<3, apply esplicito archivia con
  reason/deleted_at/archived_at, restore, mai DELETE fisico.
- Legacy MCP auto-decay/dedup eseguivano DELETE fisico: ora dry-run default,
  apply esplicito soft-archive/decay confidence, schema tool aggiornato.
- Retrieval: recall budget default 800 token stimati, dedup hash esatto,
  conflict flag stesso topic_key, semantic ordinato recente, hybrid filtra
  deleted; store exact-dedup/topic_key.
- Async MemoryStore: SQLite/embedding in `asyncio.to_thread`.
- Migrazione additive user_version=1: dry-run, backup SQLite automatico 600
  prima apply su DB esistente, colonne hash/topic/retention, indici,
  integrity_check, versione futura rifiutata. CLI
  `scripts/fang-memory-storage audit|migrate [--apply]`.
- Engram timeline flag corretto; quality gate espone owner layers reali.

Non fatto/gate: merge memory/fangbridge/Engram, purge fisico, chmod DB reali,
ingestione transcript reali, semantic vector DB residente. Rollback codice:
revert commit R4; rollback migrazione: restore backup pre-R4 verificato.

Recap R5: gateway/provider/API, quota reservation/commit, retry/breaker reali,
provider catalog free-first, Meta-Router vs Gateway, OpenAI/SSE contract.
Nessun push/CodeWhale, pinning esclusa.
