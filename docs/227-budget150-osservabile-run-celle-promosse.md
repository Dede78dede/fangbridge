# Fase227 — Budget 150 osservabile + 5 run reali celle promosse

Data: 2026-12-28. Decisione operator: budget residente 150 MiB **osservabile**,
non bloccante; 5 run reali per cella promossa, zero-pay.

## Budget
- budget_evaluation in footprint snapshot/KPI: limite150 MiB, mode
  observable, blocking=false, alert_over_budget con headroom.
- Superamento: alert operator/KPI, nessuna azione automatica/kill/declassamento.
- Misura local-host: residente ~4,65 MiB, plus-core ~4,78 MiB, headroom ~145,35 MiB.
- Bloccante solo nuova decisione operator dopo misura CodeWhale TUI+core MCP
  in sessione reale (gap dichiarato Fase222).

## Run reali zero-pay (distinti dai gate Fase209/216)
Runner scripts/fang-promoted-runs run --record, ledger unico
promoted-cells-real-runs-fase227 +10 eventi, solo metadati/hash.

| Cella | Run | OK | Qualita media | Token | Latenza | Critici |
|---|---:|---:|---:|---:|---:|---:|
| PUBLIC evidence+skeleton Inferway free | 5 | 5 | 1.0 | 1977 totali | 4,2-7,1 s | 0 |
| INTERNAL complex discovery Atlas locale | 5 | 5 | 1.0 | 346-399 contesto/run | 2,3-3,2 ms search | 0 |

PUBLIC: evidenza deterministica locale, skeleton Risposta/Perche/Caveat,
118-151 parole (<=180), rubric corretta/sezioni/parole. INTERNAL: Atlas
cache hit load ~35 ms sessione, top3 con id/stato attesi, network_calls=0,
mai free/web. Entrambe execution promoted_cell.

## Lettura onesta
- Uso promosso funziona su task reali controllati; non e prova universale
  ne nuovo gate promozione. Review/declassamento se inutilizzate/regressive.
- PUBLIC free latenza secondi: adatta esplorazione, non interattivo stretto.
- INTERNAL search ms esclude import CLI/cache load sessione dichiarati.

## Rollback
Budget: rimuovi budget_evaluation/config budget_observable. Celle:
promoted=false per cella in config/lane-allocator.toml; core-lite invariato.
