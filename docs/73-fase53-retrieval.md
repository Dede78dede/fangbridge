# 73 — Fase 53: retrieval benchmark stadio 1 capability (offline)

Data: 2026-12-22. Esecutore CodeWhale, offline. Registro: 87. Fonte criteri:
doc 86 §Discovery progressivo. Scope: solo benchmark, nessun wiring.

## Metodo

Benchmark riproducibile e deterministico dentro lo stadio 1 della capability
discovery (`src/fangbridge/capability`), confronto tra due metodi di ranking
sullo stesso dataset `config/capability-eval-cases.json`:

- `fts5_tag` (attuale): FTS5 su (id, alias, description, tags) + rerank
  strutturato (overlap tag/trigger).
- `keyword_overlap` (baseline): overlap semplice keyword/tag, nessun indice.

Metriche: recall@5, recall@10, latenza p95 (ms), RAM processo (RSS).

## Risultati (verificati)

- recall@5 = 1.0 · recall@10 = 1.0 — sia `fts5_tag` sia `keyword_overlap`.
- latenza p95: `fts5_tag` 0.398 ms · `keyword_overlap` 2.146 ms.
- RSS processo: 28 MB.
- pytest `tests/test_fase53_retrieval_benchmark.py`: 5 passed; ruff pulito.

## Caveat

- Query derivate dal catalogo (`mcp-catalog.json`, `classifica-99-server.csv`,
  note trigger meta-router): i termini ricorrono direttamente nelle card, quindi
  il dataset è **facile**. recall 1.0 è atteso su questo eval e **non** dimostra
  generalizzazione a query utente nuove.
- Riferimento FTS5 recall@5 = 0.9667 (Fase 45, Kaprekar RAG, docs/65): dataset/
  corpus **diverso**, non confrontabile con i numeri di questa fase.

## Embedding / vettori — gate su carta (NON adottati)

Voyage, Jina, sqlite-vec, ONNX valutati solo su carta: nessuna installazione,
nessuna registrazione. Baseline FTS5+tag già a recall 1.0 con p95 0.398 ms
sul dataset capability; vettori non dimostrati migliori e stack pesante su local-host
(precedenti rinvii Promptfoo/Serena/Lean/marimo/OR-Tools/sqlite-vec, RAM ~3,4 GiB).
Gate riattivazione: query reali operator con rilevanza dichiarata, recall
strettamente > baseline a parità citazioni/stato epistemico, stack leggero
misurato su local-host (REGISTRO-SCARTI §Fase 53).

## Wiring

**NON attivato**: nessun runtime usa il benchmark o un nuovo metodo di ranking.
Flag/gate restano ad operator.

## File Fase 53 (repo, commit locale SOLO file Fase53, nessun push)

- `src/fangbridge/capability/benchmark.py`
- `src/fangbridge/capability/discovery.py` (metodo `rank` stadio 1+2)
- `scripts/fang-retrieval-benchmark`
- `tests/test_fase53_retrieval_benchmark.py`
- `docs/73-fase53-retrieval.md` — questo documento.
