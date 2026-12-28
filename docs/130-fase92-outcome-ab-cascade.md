# 130 — Fase92 outcome reali, A/B shadow, cascade/context

Data 2026-12-25.

## DONE dimostrato

- `src/fangbridge/outcome_ab.py`: ledger SQLite fuori repo mode600,
  solo hash task/metadati token/latenza/qualita/verifier/outcome/critical;
  mai prompt/risposta/segreti. Route free_public rifiutata non-PUBLIC.
- A/B deterministico hash experiment+task, split configurabile, report
  control/treatment e per route: n, success, critical, cache-miss totale/
  media, qualita media, latenza p50.
- Import idempotente run reali CodeWhale da budget ledger come campioni
  etichettati `codewhale-real-runs`; nessun outcome inventato.
- CLI `scripts/fang-outcome-ab report|import-budget|record|variant`.
- Cascade/context Fase83 resta shadow: promozione richiede >=25 campioni
  reali per variante, zero critici, qualita non inferiore, miss/task -20%
  o beneficio equivalente, rollback e gate operator.

## BLOCKED / non dichiarato

Outcome A/B reali sufficienti non esistono ancora: servono uso reale nel
tempo. Report dichiara samples_enough e promotion eligible=false sempre
finche operator non approva. Provider free Fase91 senza chiave non entra
in A/B live.

Rollback: revert commit; ledger fuori repo cancellabile da operator.

Evidenza reale 2026-12-25: import-budget 11 run CodeWhale etichettati,
Flash n=6 miss media 13612, Pro n=5 miss media 34236, critical 0,
qualita/latenza assenti nel budget ledger quindi null, campioni A/B
insufficienti. Nessuna promozione.
