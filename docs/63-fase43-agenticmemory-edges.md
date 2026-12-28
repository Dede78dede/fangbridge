# Fase 43 — AgenticMemory: piano + prototipo edges read-only

Data: 22 dicembre 2026, notte. Base: roadmap report 51 §2.11,
decisione D2 approvata da operator (edges SQLite prima, RainEngine
dopo), ADR 0007. Repo `~/.deepseek` su local-host, master base `5cd5a8b`,
working tree pulito all'avvio, RAM disponibile ~1,25 GB, sequenza
singola. **Nessun push** (push solo a fine Fase 45, repo privato).

## 1. Analisi preliminare (evidenza)

- DB live `data/memory.db`: 2.575 memorie, FTS5 external-content
  allineata (Fase 33). Ma il corpus e' in gran parte stress/test:
  920 contenuti distinti su 2.575, 1.455 righe <20 caratteri,
  lunghezza media 54, `tags` e `linked_ids` vuoti su tutte le righe,
  collection quasi solo `observation`. `data/tiered_memory.db`
  (L0–L3 + causal_links) e' vuota (0 righe per tabella).
- Nessun codice edges/AgenticMemory/RainEngine esistente; Engram
  locale e' un binario esterno con bridge HTTP, **nessun riuso
  jamjet-engram**: plane-code/review crate non necessaria in questa
  fase (registrato in REGISTRO-SCARTI).
- Profilo memoria attivo: 7 server; catalogo 117 entry (runtime,
  gitignored). Nessuna sessione CodeWhale pesante attiva al check.

Conseguenza di design: un benchmark "query reali" con rilevanza
inventata su questo corpus sarebbe fabbricato. Il prototipo gira
su **copia** del DB (backup API, `~/backups-fangbridge/
fase43-20261222/memory-copy.db`), DB live intatto e senza tabella
edges; il gate ADR 0007 resta sulle query reali di operator.

## 2. Piano + prototipo implementato

- **`mcp-servers/fang_memory_edges.py`** (stdlib-only): tabella
  `edges(id, subject, predicate, object, ts, provenance,
  epistemic_status)` nello stesso SQLite, indici subject/object/
  predicate, unicita' (subject,predicate,object,provenance),
  CHECK su stato epistemico (`demonstrated|derived|analogy|
  conjecture|pasted_unverified`, pesi dichiarati). Nodi
  `memory:<id>` / `entity:<nome-normalizzato>`.
  Estrazione deterministica senza LLM: `mentions` da vocabolario di
  dominio dichiarato + CamelCase/acronimi/snake_case,
  `relates_to` da frecce esplicite; provenance per-arco con id
  memoria sorgente. `neighbors` BFS 1–2 hop limitata.
  Retrieval `search_expanded`: seed FTS5 + 1 hop da entita' query +
  2 hop memory→entity→memory, punteggio grafo = somma IDF delle
  entita' condivise, entita' hub (df>50) escluse, fusione RRF
  pesata `1/(60+fts_rank) + 0.5/(60+graph_rank)`, dedupe per
  contenuto. Senza tabella edges degrada onestamente a FTS5-solo.
  CLI (`scripts/fang-memory-edges`): stats/build/drop/search/
  neighbors/bench; **scritture rifiutate sul DB live** senza
  `--allow-live` esplicito. Rollback = `drop` (DROP TABLE).
- **MCP `fangbridge-memory-edges`** read-only (DB `mode=ro`, 3 tool:
  `edges_stats`, `edges_neighbors`, `memory_search_expanded` con
  confronto FTS vs expanded nella stessa risposta). Entry catalogo
  **experimental/disabled** (catalogo 118), **fuori dal profilo
  memoria** (7 invariato) finche' il gate non e' superato.
- Build sulla copia: 2.575 memorie scansionate, **1.447 archi**
  (1.402 mentions + 45 relates_to), 104 entita' distinte, 660
  memorie con almeno una menzione, 779 nodi. Entita' hub: engram
  (267), deepseek (183), mcp (107), codewhale (89), fangbridge (82).

## 3. Benchmark vs FTS5-solo (metodo dichiarato, risultato negativo)

Known-item con entita' mascherata: memorie reali distinte
(len≥60, ≥1 entita', ≥4 parole utili) → query = 4 parole piu' rare
esclusi i token-entita', rilevante = la memoria sorgente. Solo
**61 casi eleggibili** su 2.575 memorie (dato in se' sul corpus).
Seed 43, sulla copia:

| Metodo | recall@5 | recall@10 | latenza mediana |
|---|---|---|---|
| FTS5-solo | **0,9508** | **1,0000** | **0,85 ms** |
| FTS5+edges 1–2 hop | 0,9016 | 0,9016 | 16,4 ms |

Prima versione senza hub-cap/IDF: recall@5 0,7377 — gli hub
collegano tutto con tutto e inondano la fusione; le correzioni
principiate (hub-cap, IDF, RRF pesato, dedupe) recuperano a 0,90
ma **non battono la baseline**. Query qualitative reali (memoria/
provenance, DeepSeek/ExampleISP, profilo MCP, embedding/FTS5) confermano:
top espansi dominati da duplicati e comandi bash, nessuna memoria
rilevante nuova emersa; "Kaprekar 6174" assente dal corpus (0 hit
entrambi). Il ground truth sintetico nei test dimostra che il
meccanismo 2-hop funziona quando il grafo e' pulito: il limite
misurato e' corpus+estrazione, non l'algoritmo.

**Gate ADR 0007 NON superato.** Nessuna promozione: DB live senza
tabella edges, MCP experimental disabled fuori profilo, rinvio con
condizioni in REGISTRO-SCARTI (query reali operator con rilevanza
dichiarata da lui, oppure corpus ripulito da stress/duplicati e
archi manuali/LLM con stato epistemico). RainEngine resta dopo,
come da D2; ts+provenance rendono gli archi gia' compatibili.

## 4. Verifica

- `tests/test_fase43_agenticmemory_edges.py`: **8 passed** (schema/
  validazione/drop-rollback, estrazione deterministica, provenance/
  neighbors, ground truth sintetico 2-hop dove FTS manca,
  degradazione onesta senza edges, struttura bench, CLI rifiuta
  live + MCP read-only end-to-end, catalogo experimental fuori
  profilo). Ruff pulito sui file di fase.
- Subset CI 35 file (aggiunto test Fase 43 a ci.yml): **296 passed,
  7 skipped**, sequenza singola (288 Fase 42 + 8 Fase 43).
- Smoke MCP su copia: tools/list 3 tool, edges_stats/search ok.
  Live verificato intatto: `edges_table: absent`.
- Registri/config reali aggiornati: COESIONE, MATRICE-COERENZA,
  REGISTRO-SCARTI (rinvio+condizioni, plane-code non necessario),
  DECISIONS, TEST_REGISTRY, ROADMAP-INTEGRAZIONI-APPROVATE,
  ADR 0007 (conferma Fase 43), catalogo runtime 118 entry
  (backup pre-modifica in fase43-20261222), CI subset.
- Rollback: `fang-memory-edges --db <copia> drop` + rimozione entry
  catalogo + `git revert` del commit; copia DB in
  `~/backups-fangbridge/fase43-20261222/` per il gate operator.

## 5. Blocchi, residui, note

- **Blocco/gate registrato**: promozione edges rinviata (evidenza
  §3). Prossimo passo utile non e' altro codice: query reali di
  operator (5–10, con cosa si aspetta di ritrovare) e/o pulizia
  corpus (dedupe, rimozione stress) come fase dedicata.
- Residui dichiarati: estrazione regex perde entita' minuscole
  fuori vocabolario; latenza expanded ~16 ms (accettabile, ma
  20× FTS); bench known-item favorisce strutturalmente FTS (termini
  dalla sorgente) — misura il danno dell'espansione, non il beneficio
  su mismatch di vocabolario, che richiede le query di operator.
- **Nota sicurezza (azione registrata)**: l'URL del remote `origin`
  contiene una credenziale embedded in chiaro nella config git
  locale (valore non letto, non riportato, non usato oltre git
  locale). **Azione obbligatoria prima del push di fine Fase 45:
  rotazione della credenziale e passaggio a credential helper/SSH.**
  Nessun push in questa fase.
- Checkpoint Task Observer di fase da registrare lato orchestratore
  (subagenti solo report).
- Commit locale con scan segreti, nessun push (fine Fase 45).
  Copia PC: `docs/63-fase43-agenticmemory-edges.md` nel repo.
