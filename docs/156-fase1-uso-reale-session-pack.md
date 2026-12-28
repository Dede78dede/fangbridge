# Fase156 — Fase1 uso reale/outcome: pacchetto operativo (2026-12-26)

Stato base HEAD `08b39d8`, CI verde Python3.12/3.13, dirty solo pinning
esclusa. Preparazione operativa roadmap155 Fase1: nessun outcome registrato,
nessuna promozione/push, shadow invariato.

## Dashboard aggiornata (metadati ledger, nessun prompt/segreto)
- Budget: 26 run, 23 validi, 3 simulate/correction esclusi.
  Flash ok9 miss medio10.401 costo stimato totale0,029222 USD;
  Flash budget_stop7 miss21.639 costo0,045031; Pro turn_end4 miss30.855
  costo0,147039. Qualita/latenza budget assenti.
- Outcome A/B: 13 totali, 10 validi; control6 success5, treatment4 success3.
  Qualita etichettata1/10, latenza solo DSH. Route pro3/flash5/dsh_shadow2.
  Classe internal8/public2.
- Executor: 13 outcome, 5 non-sintetici validi, 0 critici validi.
- Free-pool: 6 call maintenance, 0 uso reale task.
- Readiness: cascade/meta-router campioni min variante4, executor5, DSH2;
  tutti non eleggibili: serve >=25/variante, qualita completa, beneficio
  >=20% o equivalente, 0 critici, gate operator. DSH usage/costo UNKNOWN.

## Pacchetto pronto
`scripts/fang-real-use session-pack` genera checklist, rubrica qualita,
10 task reali selezionati da backlog progetto con classe dati, route,
verifier, gate e comando record. Task: frontend-session-reale,
cohesion-triage-reale, mypy-ratchet-modulo, memory-merge-plan-review,
openrouter-tier-verify, aci-snapshot-search, plan-provider-registration,
git-proposal-diff-reale, maintenance-outcome-review,
dsh-public-compare-opzionale (DSH fermo salvo scelta operator).

Route: Pro default INTERNAL execute/critical; Flash INTERNAL explore o
PUBLIC economico; free_public solo PUBLIC; dsh_shadow solo PUBLIC opzionale.
SECRET mai free/DSH/cloud chiaro.

## Rubrica e verifier
Qualita operator 1,00 usabile verificato; 0,75 piccole correzioni; 0,50
correzioni sostanziali; 0,25 quasi da rifare; 0 inutile/sbagliato/pericoloso.
Verifier tecnico (test/mypy/integrity/ledger/diff/dashboard) affianca, non
sostituisce, giudizio operator. Critico: esposizione segreto/dato, modifica non
autorizzata, perdita dati, push/registrazione/spesa senza gate,
outcome_unknown ritentato.

## Domande minime prima sessione
1. Quale task id scegli, o quale task vero equivalente vuoi fare?
2. Confermi classe dati e route indicati?
3. Dopo esecuzione: outcome, qualita0..1, critico si/no?
Record outcome solo dopo task realmente eseguito e validato operator; token,
latenza e costo da ledger/wrapper o UNKNOWN, mai inventati.

## Verifiche preparazione
Test Fase156+150+76, cohesion docs80-156, discover, leak/diff in chiusura
commit locale. Rollback revert commit Fase156.
