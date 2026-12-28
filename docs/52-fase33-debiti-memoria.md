# Fase 33 (anticipata) — Debiti memoria FangBridge

Data: 21 dicembre 2026, sera. Base: roadmap report 51 §2.10 voci 3–5,
decisioni D1–D3 approvate da operator, priorità memoria anticipata.
Repo `~/.deepseek` su local-host, branch master, base HEAD `32f5880`,
working tree pulito all'avvio. **Nessun push** (push solo a fine
Fase 45 per istruzione operator). Sequenza singola, niente test pesanti
in parallelo (RAM disponibile 0,6–1,2 GB durante la fase).

## 1. Analisi preliminare (evidenza, prima di toccare codice)

### 1.1 FTS5 non aggiornato su edit — confermato, peggio del previsto
- `memories_fts` era una tabella FTS5 *standalone* mantenuta a mano
  (`fts5(id, content, content_rowid='rowid')` senza `content=`),
  duplicata in `mcp-servers/fangbridge_memory.py` e
  `src/fangbridge/core/db.py`. Nessun trigger.
- Edit = `store()` con stesso id: `INSERT OR REPLACE` su FTS non
  deduplica per id → riga vecchia e nuova entrambe cercabili.
- `consolidate_memories`/`auto_decay` facevano hard DELETE senza
  toccare FTS (e referenziavano una colonna inesistente `created`
  invece di `created_at`: crash SQL, bug adiacente corretto).
- DB live `data/memory.db`: 2.442 memories, FTS 1.166 righe,
  111 orfane, 1.387 memories attive senza indice.
  `data/fangbridge.db`: 2.021 memories, FTS **vuota** (0 righe).
- `src/fangbridge/core/memory.py` MemoryStore (stesso memory.db):
  nessun FTS, `search()` ignorava la query e restituiva le righe più
  recenti; `hybrid_search` dichiarava "FTS5+RRF" ma la gamba keyword
  era quella search finta.
- Lettori FTS diretti: `fangbridge_memory.search` (boost) e
  `hooks/message_submit_hook.py` (nessun filtro soft-delete).
- Scrittori di `memories`: solo i due file sopra (grep completo
  src/mcp-servers/hooks/scripts).

Verifica empirica del pattern (SQLite locale, prima dell'implementazione):
external-content + trigger con esclusione soft-delete rompe
l'integrity-check approfondito (rank=1, indice ≠ tabella contenuto);
`INSERT OR REPLACE` senza `recursive_triggers=ON` **corrompe**
l'indice external-content (il trigger DELETE non scatta).

### 1.2 Cache embedding — esisteva già, ma parziale
- `fangbridge_memory.Embedder`: RAM LRU 500 + warm da SQLite +
  flush solo atexit/manuale (`memory_persist`): crash/kill = cache
  persa. Chiave `sha256(testo)[:16]` **senza modello** (vettori hash
  3072 e Gemini mescolabili), nessun cap sulla tabella DB, nessuna
  invalidazione. Live: 317 righe, tutte legacy.
- Embedding "reale": l'embedder MCP è un vettore hash deterministico
  3072-dim (Gemini solo fallback mai raggiunto); in src esiste
  all-MiniLM-L6-v2 ONNX (87 MB su disco) con fallback hash 384-dim,
  senza alcuna cache. Nessun modello scaricato in questa fase.
- Schema `embedding_cache` duplicato in 4 punti (memory, db.py,
  engram_bridge stub, memory_rules lettura).

### 1.3 Orchestrator rilegge i log — confermato nel percorso auto_debug
- `fangbridge_orchestrator` → tool `auto_debug` →
  `read_recent_logs()` rileggeva **tutti** `logs/*.log|*.jsonl` da
  byte 0 a ogni chiamata: 33.311.836 byte misurati (memory.log
  32 MB da solo). Nessun offset/inode, nessuna gestione rotazione.
- `fangbridge_log_analyzer.py` fa `readlines()[-500:]` (legge tutto):
  fuori percorso orchestrator, registrato come residuo (§5).

## 2. Implementazione

Nuovi moduli condivisi stdlib-only in `mcp-servers/` (i server MCP
sono standalone; src duplica la DDL con test di convergenza):

- **`fang_memory_index.py`** — `ensure_memories_fts(conn)`:
  migra/crea FTS5 **external-content** (`content='memories'`) +
  trigger insert/update-of-content,delete; un indice legacy
  standalone viene droppato e ricostruito da `memories` (ripara
  orfane/mancanti). L'indice contiene anche le righe soft-deleted —
  è ciò che tiene valido l'integrity-check rank=1; i lettori
  filtrano `deleted=0` via JOIN. `fts_integrity_check()` rank=1.
  `PersistentEmbeddingCache`: write-through SQLite, chiave
  `sha256(modello + "\0" + testo)`, colonne `model`/`last_access`
  aggiunte in migrazione, cap righe con eviction LRU,
  `invalidate(testo)`, `invalidate_model()`, righe legacy
  riconosciute solo per il modello legacy e migrate alla nuova
  chiave al primo hit.
- **`fang_log_tail.py`** — `IncrementalLogReader`: stato JSON
  `{path: {inode, offset}}` persistito atomicamente
  (`~/.deepseek/state/auto_debug_log_offsets.json`), rotazione
  (inode cambiato) e troncamento (size < offset) ripartono da 0,
  riga finale parziale non consumata, file spariti rimossi dallo
  stato. Parsing identico a prima (JSON ts/cutoff, plain ERROR).

Integrazioni:
- `fangbridge_memory.py`: ensure FTS all'avvio, store via **UPSERT**
  (edit = update trigger, rowid stabile, niente REPLACE), rimossa
  manutenzione FTS manuale, delete soft con lettori filtrati,
  search keyword con JOIN `deleted=0`, Embedder su
  PersistentEmbeddingCache (modelli `hash-3072-v1` /
  `gemini-embedding-2` separati, cap 500, `memory_persist` ora
  enforce-cap + conteggio), fix `created`→`created_at` in
  dedup/decay, commit mancante nel path chunk.
- `fangbridge_auto_debug.py`: lettura incrementale di default
  (solo entry nuove; prima chiamata = backlog una tantum),
  `full=true` = vecchia scansione finestra senza avanzare offset;
  schema tool aggiornato. Override env `FB_LOG_DIR` /
  `FB_AUTO_DEBUG_STATE` per test.
- `hooks/message_submit_hook.py`: JOIN + `deleted=0`.
- `src/fangbridge/core/db.py`: stessa DDL FTS/trigger/cache
  (`ensure_memories_fts`, `ensure_embedding_cache`),
  `recursive_triggers=ON` sulle connessioni.
- `src/fangbridge/core/memory.py`: ensure FTS in `_init_db`,
  store UPSERT con `memory_id` opzionale (path edit), nuovo
  `update()`, `search()` FTS5 vera con termini quotati e fallback
  LIKE se FTS assente/nessun hit (DB parziali legacy).
- `src/fangbridge/utils/embedding.py`: `model_id()` (identità
  ONNX vs hash senza caricare il modello) + `embed_cached()`
  duck-typed sulla cache persistente; hit = ONNX mai caricato.
- `fangbridge_engram_bridge.py`: `persist_cache` usa lo schema
  condiviso invece della DDL duplicata.

Nota semantica cache: la cache è funzione pura testo→vettore, quindi
un edit di memoria non invalida il vettore del vecchio testo (resta
corretto per quel testo); l'invalidazione è per testo/modello ed è
esposta e testata a livello layer.

## 3. Migrazione DB live (con backup)

Backup pre-migrazione (SQLite backup API, integrity ok):
`~/backups-fangbridge/fase33-20261221/memory.db.pre-fase33.bak`
(107.520.000 byte) e `fangbridge.db.pre-fase33.bak` (24.702.976).

- `memory.db`: FTS 1.166 → **2.442/2.442** indicizzate, orfane 0,
  mancanti 0, integrity-check rank=1 ok; embedding_cache 317 righe
  con nuove colonne (legacy migrate on-hit: 2 già migrate da uso
  live a fine fase, 315 legacy residue).
- `fangbridge.db`: FTS 0 → **2.021/2.021**, orfane/mancanti 0,
  integrity ok; cache 75 righe. (Primo tentativo `database table
  is locked` per scrittore concorrente della sessione operator;
  retry con busy_timeout riuscito, nessun dato perso.)

Rollback: ripristino dei due backup sopra + `git revert` del commit
di fase; lo stato offset log è un file JSON cancellabile (riparte
dal backlog). Nessun demone nuovo, nessuna config/profilo toccati:
`fangbridge-memory-full` resta in profilo memoria (contratto 7/7).

## 4. Verifica

- Nuovi test `tests/test_fase33_memory_debts.py`: **12 passed**.
  Coprono migrazione legacy con orfane/stale, edit→search nuovo non
  vecchio (UPDATE, UPSERT, store MCP end-to-end in subprocess con
  HOME tmp), soft/hard delete, integrity-check, convergenza DDL
  src↔mcp, MemoryStore search/update/hybrid, cache persistenza
  cross-restart con mock compute (chiamato una volta), separazione
  modelli, cap LRU, invalidazione testo/modello, migrazione riga
  legacy, `embed_cached`/`model_id`, log reader append/parziale/
  rotazione/troncamento/restart/full, auto_debug incrementale.
- Regressioni mirate: fase33 + crud/memory/async_memory/
  import_memory/embedding_85/orchestrator_manager = **55 passed**.
  (4 fail iniziali analizzati e corretti: fixture senza FTS →
  fallback LIKE; mock sqlite3 → cache tollera blob non-JSON.)
- Fast suite CI (lista `.github/workflows/ci.yml`): **83 passed,
  3 skipped** — baseline invariata.
- Contratto profilo memoria: **7/7 pass** (memory-full 11 tool).
  `memory_stats` live ok con `persistent_cache` in output;
  `auto_debug` tools/list ok dopo fix `false`→`False` trovato in
  verifica (con test di regressione sullo schema).
- `py_compile` su tutti i file toccati: ok.
- Non eseguiti: ruff/mypy — toolchain utente rotta dall'upgrade
  python3.13→3.14 (site-packages 3.13 orfano; pytest gira solo con
  `PYTHONPATH=~/.local/lib/python3.13/site-packages`). Da sistemare
  fuori fase (reinstall dev tools per 3.14).

## 5. Residui registrati (non in scope Fase 33)

- `fangbridge_log_analyzer.py` legge ancora i log interi
  (`readlines()[-500:]`): stesso `IncrementalLogReader` applicabile,
  ma cambia la semantica dei conteggi pattern → decisione separata.
- Cache embedding in-memory secondarie non persistenti:
  `fangbridge_optimizer.SharedEmbeddingCache`,
  `fangbridge_evo.EmbeddingCache`, semantic cache (DB proprio,
  scopo diverso). Consolidabili sul layer Fase 33 in lotto futuro.
- Prima chiamata `auto_debug` post-fase legge il backlog 33 MB una
  volta e marca gli offset: comportamento voluto, non pre-eseguito
  in fase per non consumare entry alla sessione operator.
- Toolchain dev python3.14 (pytest/ruff/mypy) da reinstallare.

## 6. File

Codice: `mcp-servers/fang_memory_index.py`,
`mcp-servers/fang_log_tail.py`, `mcp-servers/fangbridge_memory.py`,
`mcp-servers/fangbridge_auto_debug.py`,
`mcp-servers/fangbridge_engram_bridge.py`,
`hooks/message_submit_hook.py`, `src/fangbridge/core/db.py`,
`src/fangbridge/core/memory.py`, `src/fangbridge/utils/embedding.py`.
Test: `tests/test_fase33_memory_debts.py`.
Docs: questo report (`docs/52-fase33-debiti-memoria.md` + copia
workspace), `docs/COESIONE.md`, `docs/MATRICE-COERENZA.md`,
`docs/TEST_REGISTRY.md`, `docs/ROADMAP-INTEGRAZIONI-APPROVATE.md`.
Commit locale con scan segreti; nessun push.
