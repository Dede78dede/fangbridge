# 131 — Fase93 discovery/skill/memory/meta-router

Data 2026-12-25.

## DONE dimostrato

- Skill registry: tag/trigger derivati deterministici da nome+descrizione
  quando frontmatter assente (max12, stopword), senza modificare 288 file
  skill terzi; search FTS5 max3, injection esclusa, trusted/risk invariati.
- Meta-router cache: chiave include catalog version + hash
  component-state/tool-catalog/mcp-catalog (`trust-policy-registry`),
  quindi policy/registry/trust change invalida cache safe-read.
- DB merge: `src/fangbridge/memory_merge.py` + CLI
  `scripts/fang-memory-merge plan|apply-copy`. Plan conteggi/hash/topic
  conflict; apply solo su copia separata, backup target 600, schema
  additive, insert hash nuovi, conflict topic marcato, integrity,
  rollback restore backup, nessun DELETE, reali intatti.
- Engram resta canonico decisioni; legacy memory opt-in; fangbridge.db
  audit/read-only; transcript reali non ingeriti; vector residente no.

## BLOCKED gate reale

Apply merge su DB reali, purge fisico, ingestione transcript reali e
vector DB: non eseguiti. Motivazione: dati personali/duplicati semantici,
beneficio non dimostrato vs Engram+FTS5, rischio conflict. Comando pronto
su copia; apply reale solo conferma operator dopo plan/backup/rollback.
Meta-router/capability promozione live: outcome Fase92 insufficienti.

Rollback: revert commit; copia merge fuori repo eliminabile da operator.

Evidenza reale copie 2026-12-25: source fangbridge 2021, target memory
3364, new_by_hash 97, duplicate 1924, topic conflict 0; apply-copy
inserted 86 hash unici effettivi, after 3450, integrity ok, backup600.
DB reali conteggi invariati.
