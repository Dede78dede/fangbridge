# Fase160 — Outcome OpenRouter tier e dashboard (2026-12-26)

Chiusura outcome del task Fase1 `openrouter-tier-verify` dopo giudizio operator.
Nessun push, nessuna promozione live/shadow, pinning esclusa.

## Registrazione

```bash
scripts/fang-outcome-ab record --experiment uso-reale \
  --task openrouter-tier-verify --route free_public --outcome ok \
  --data-class public --quality 1 --verifier operator \
  --source operator-session
```

- Outcome ledger id **15**, variante deterministica **treatment**.
- Qualita **1**, critico **no** (flag `--critical` omesso), giudizio operator
  2026-12-26 01:54 CET sulle evidenze Fase159: fascia free reale
  50/giorno dimostrata, `data_collection=deny` canonico PUBLIC only,
  prova minima cost0.
- Token/latenza/costo nel record: nessun valore inventato; la prova
  Fase159 (15 token, cost0, 1,47s) resta evidenza nel doc159, non
  usage di sessione operator.

## Dashboard aggiornata

`scripts/fang-real-use markdown` dopo registrazione:

- Budget ledger: 27 run, validi 24, simulate/correction esclusi 3.
- Outcome A/B: 15 totali, validi 12; control 6, treatment 6
  (serve 25/variante).
- Route free_public valida: n1, success1, critici0, qualita1/1
  media1.0, costo UNKNOWN nel ledger (nessun usage registrato).
- Readiness cascade/meta-router: campioni validi6, critici0,
  qualita etichettata3/6; blocchi 25/variante, beneficio >=20% da
  dimostrare, gate operator.
- Lazy-executor: validi5, qualita0/5, non eleggibile.
- DSH shadow: validi2, qualita1/2, usage/costo UNKNOWN, non eleggibile.
- Free-pool: 6 call, non-maintenance 0; il task verifica tier non e
  uso free-pool di produzione.

## Verdetto

Secondo outcome uso-reale con qualita operator piena registrato.
Due campioni etichettati non promuovono nulla: free resta PUBLIC only
con deny, shadow resta shadow, promozione solo >=25 validi/variante,
zero critici, qualita non inferiore, beneficio misurato e gate operator.
Privacy account OpenRouter (training/ZDR) resta gate operator in dashboard.
