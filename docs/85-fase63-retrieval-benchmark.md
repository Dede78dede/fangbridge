# 85 — Fase63 retrieval embed/rerank/search/docs benchmark

Data: 2026-12-24. Owner operator, Muse diretto (saldo DeepSeek esaurito,
nessuna ricarica paid), CodeWhale non usato. Corpus pubblico sintetico
24 documenti / 12 query holdout parafrasate, classi dati PUBLIC soltanto.
Provider trial/free public-only; SECRET e INTERNAL rifiutati prima del
trasporto nel modulo. Nessun vector DB, daemon o promozione live.

## Risultati verificati su local-host

| Metodo | Recall@5 | Recall@10 | MRR | Latenza totale | Chiamate | Stato |
|---|---:|---:|---:|---:|---:|---|
| FTS5 BM25 locale | 0.667 | 0.750 | 0.792 | 3.8 ms | 0 | ok |
| Cohere embed-multilingual-v3.0 | 0.958 | 1.000 | 0.958 | 20.3 s | 2 batch | ok, dim 1024 |
| Cloudflare @cf/baai/bge-m3 | 1.000 | 1.000 | 0.958 | 40.6 s | 2 batch | ok, dim 1024 |
| Cloudflare bge-reranker-base su FTS5 top10 | 0.750 | 0.750 | 0.833 | 14.6 s | 12 | ok |
| Cohere rerank-multilingual-v3.0 su FTS5 top10 | — | — | — | 15.9 s | 11 | 429 trial 10 call/min |
| NVIDIA embed (3 modelli provati) | — | — | — | 0.7–2.1 s | 1 ciascuno | 410 model EOL |

RSS processo benchmark: 33.6 MB. Latenze provider includono rete EXT/ExampleISP
e batch intero corpus+query: non sono latenza per singola query a regime.
Quota: embed batch efficiente (2 chiamate per 24 doc + 12 query);
rerank per-query costoso in quota (12 chiamate), Cohere trial satura a
10/min. Cloudflare consuma Neurons Workers AI free (10.000/giorno
dichiarati in config), quantità per chiamata non esposta nella risposta
misurata: da ledgerizzare come stima, non come misura.

## Decisione

- FTS5 resta baseline/default locale: istantaneo, offline, zero quota,
  adatto INTERNAL.
- Embed remoto batte FTS5 sul holdout semantico (recall@10 1.0 vs 0.75)
  ma solo PUBLIC/trial e latenza alta: candidato shadow per corpus
  pubblico/docs, con cache embedding per hash documento e batch.
  Cloudflare bge-m3 recall@5 migliore, Cohere più veloce in questa prova;
  campione piccolo (12 query): non promuovere senza holdout più ampio.
- Rerank su candidati FTS5 migliora MRR (0.833 vs 0.792) senza nuovo
  recall: utile solo se candidati già buoni; quota per-query lo rende
  secondario rispetto a embed+cache.
- NVIDIA embedding non disponibile: nv-embedqa-e5-v5, llama-3.2-nv-
  embedqa-1b-v2 e nv-embed-v1 tutti 410 EOL verificati. Registrare come
  scarto temporaneo, riprovare solo con modello catalogo corrente.
- Nessun nuovo tool MCP residente in Fase63: schema core-lite invariato.
  Glue riusabile in `src/fangbridge/retrieval.py` + script benchmark;
  eventuale `fang_embed/fang_rerank` solo dopo gate operator con cache,
  ledger crediti e holdout ampio.

## Artefatti e rollback

- `src/fangbridge/retrieval.py`: FTS5, metriche, cosine, client
  Cohere/Cloudflare/NVIDIA tipizzati, guard classe dati, trasporto
  iniettabile per test offline.
- `scripts/fang-fase63-retrieval-benchmark`: corpus/query riproducibili,
  `--offline` solo FTS5; segreti per nome da fonte unificata, mai stampati.
- `tests/test_fase63_retrieval.py`: 3 test offline (FTS5/metriche,
  embedding ranking, rifiuto SECRET/INTERNAL pre-trasporto).
- Rollback: revert commit Fase63; nessun config/profilo MCP modificato,
  manutenzione daily free invariata, default deepseek-v4-pro invariato.

## Rischi residui

Campione holdout piccolo e sintetico; latenza rete variabile; quote
trial non produzione; privacy provider public-only; embedding cache
futura deve includere hash/classe dati/modello per non riusare vettori
tra classi diverse.
