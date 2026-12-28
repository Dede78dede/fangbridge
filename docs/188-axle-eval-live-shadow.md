# Fase188 AXLE eval live shadow PUBLIC (2026-12-27)

## Stato

- Chiave `AXLE_API_KEY` installata da operator via upload, solo
  `~/.config/fangbridge/secrets.env` 600 con backup preventivo 600; valore mai
  mostrato/loggato/committato, upload rimosso.
- Environment verificato live `lean-4.28.0`, PUBLIC only, `share_url` mai
  richiesto e rimosso da output. Stato shadow, nessuna promozione core-lite.

## Tre prove Lean PUBLIC

1. `check` valida `theorem t : 1 = 1 := rfl`: HTTP 200, okay true,
   failed_declarations [], latenza wrapper 959 ms.
2. `verify_proof` statement sorry / contenuto rfl: HTTP 200, okay true,
   failed_declarations [], latenza wrapper 819 ms.
3. `check` invalida `theorem t : False := sorry`: HTTP 200, okay true ma
   failed_declarations [t], warning declaration uses sorry/incomplete,
   latenza wrapper 705 ms.

Correzione sicurezza Fase188: wrapper `ok` ora richiede anche
`failed_declarations` vuoto; una prova sorry non puo risultare ok solo per
`okay=true`. Test mock dedicato.

Quota/crediti AXLE non riportati nelle risposte: UNKNOWN, non dichiarare
consumo zero. Promozione solo outcome reali, zero critici, beneficio e gate operator.
