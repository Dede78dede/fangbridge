# 86 — Shadow embed Cloudflare vs Cohere

Data: 2026-12-24. Decisione operator: shadow Cloudflare vs Cohere, poi
raccomandazione e Fase64. Corpus pubblico sintetico discriminante
40 doc / 46 query (near-duplicate, parafrasi EN + 6 IT), PUBLIC soltanto.
Cache+ledger SQLite fuori repo ~/.local/state/fangbridge/embed-shadow.sqlite3
600, chiave sha256(provider|model|data_class|input_type|text), ledger
conteggi/latenza/stato senza testi/segreti. SECRET/INTERNAL rifiutati
pre-trasporto. Nessun default, MCP residente o schema core-lite cambiato.

| Metodo | R@5 | R@10 | MRR | Batch totale | Cache replay | Query singola p50/p95 | Errori |
|---|---:|---:|---:|---:|---:|---:|---:|
| FTS5 | 0.870 | 0.870 | 0.797 | 5.9 ms | — | — | 0 |
| Cloudflare bge-m3 | 1.000 | 1.000 | 0.983 | 35.3 s | 37.3 ms | 723/1683 ms | 0 |
| Cohere embed-v3 | 1.000 | 1.000 | 1.000 | 20.3 s | 29.2 ms | 828/2204 ms | 0 |

Entrambi 9 chiamate, 132 testi, 40 cache hit replay, 92 testi non cache,
dim 1024, RSS processo 41.4 MB. Quota stimata in testi non cache: Neurons
Cloudflare e crediti Cohere per testo non esposti nella risposta, ledger
registra unita testi/chiamate, non inventa crediti.

## Raccomandazione applicata solo shadow
Cohere primario shadow PUBLIC: MRR perfetto holdout, batch piu veloce,
cache replay simile. Cloudflare secondario/fallback shadow: recall pari,
MRR quasi pari, query singola p95 migliore in questa prova, quota Neurons
giornaliera potenzialmente piu sostenibile ma non misurata per chiamata.
FTS5 resta default locale/offline/INTERNAL. Promozione live/default,
MCP fang_embed o corpus INTERNAL richiedono gate operator separato e
holdout reale docs pubbliche. Rollback: revert commit shadow, cache
fuori repo cancellabile da operator, nessun config live toccato.
