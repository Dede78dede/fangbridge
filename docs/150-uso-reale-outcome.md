# Fase150 — Uso reale e outcome (2026-12-26)

## Audit ledger esistenti (metadati, nessun prompt/segreto)
- Budget ledger: 25 run, 22 validi, 3 simulate/correction esclusi.
  Flash explore ok 9 (miss medio ~10.401), budget_stop 7 (~21.639);
  Pro interactive turn_end 3 (miss medio ~38.938). Qualita/latenza assenti.
- Outcome A/B: 13 totali, 10 validi; control 6, treatment 4.
  Qualita etichettata 1/10 (DSH E2 fail=0), latenza solo DSH.
  Import budget fermo a 11 run storici: ledger budget piu recente non importato.
- Executor lazy: 13 outcome, 5 non-sintetici validi (cohesion 3, ram-manager 1,
  safedep 1), 0 critici validi; synthetic probe esclusi (1 timeout critico).
- Free-pool: 6 call, tutte maintenance, 0 uso reale task.
- DSH shadow: 2 campioni PUBLIC (E1 ok usage UNKNOWN, E2 fail), nessun beneficio.

## Gap strumentazione chiusi
- `src/fangbridge/real_use_outcome.py` + `scripts/fang-real-use
  report|markdown|checklist`: dashboard read-only multi-ledger, validita
  campioni (simulate/correction/synthetic/maintenance esclusi), copertura
  qualita/latenza, costo stima off-peak lower-bound o UNKNOWN senza usage,
  readiness promozione executor/meta-router/DSH con blocchi espliciti.
- `scripts/fang-outcome-ab record` esteso: output/latenza/provider/modello/
  verifier/source/variant, per registrare qualita operator in 30 secondi.
- Report skeleton generato deterministicamente; LLM/operator solo giudizio qualita.

## Protocollo uso reale (niente loop sintetico)
Checklist in `scripts/fang-real-use checklist`: task vero operator, classe dati
PUBLIC/INTERNAL dichiarata, route dichiarata, dopo qualita 0..1 e record.
A/B variante da hash task, stessa classe. Promozione solo >=25 validi/variante,
0 critici, qualita non inferiore, beneficio miss/task >=20% o equivalente,
gate operator esplicito. DSH solo PUBLIC e non promuovibile finche usage/costo
UNKNOWN. Executor qualita = esito task, non solo exit code; RAM entro reservation.

## Stato
Shadow invariato, nessuna promozione/push. Rollback: revert commit Fase150.
