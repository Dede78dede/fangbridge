# Fase184 — Sessione interattiva persistente, fine regola nuova chat

Data: 2026-12-26. Ordine operator: CodeWhale inutilizzabile, eliminare la
regola che costringe a iniziare una nuova chat a ogni messaggio.

## Causa dimostrata

Non launcher, auto-compact o session-pack: era l'hook budget TUI
(`hooks/budget_hook.py`, registrato `message_submit`+`turn_end` in
config CodeWhale) con `interactive_session_cache_miss_cap = 20000`.
Oltre soglia iniettava a ogni messaggio: "Budget STOP ... chiedi
sessione fresca; niente nuovi tool/contesto". Il modello obbediva e
rifiutava di continuare. 20k cache-miss e' sotto il costo freddo di
1-2 turni reali (13-19k miss/turno freddo; ledger interattivo con
sessioni reali 29k-136k miss): la soglia scattava quasi subito e
restava attiva per sempre in quella sessione.

Contributi secondari, non causa: `fresh_session_per_phase=true` e cap
50k/fase valgono solo wrapper headless Muse; istruzioni core
dicevano "TUI soft20k". Auto-compact 10% (~100k contesto) gia' attivo
dal 2026-12-26 pomeriggio, seam 48/96/144k.

## Correzione applicata

- `config/budget-policy.toml`: soglia interattiva 20k -> 250k
  cache-miss, dichiarata SOFT alert/checkpoint, mai stop.
  Stima costo miss Pro a soglia: 250k x 0,66 USD/1M = ~0,17 USD
  (output escluso, peak x2): alert visibile, decisione operator.
- `hooks/budget_hook.py`: rimosso Budget STOP/sessione fresca.
  70/90/100% = warn + checkpoint automatico + auto-compact,
  continuando la stessa sessione, tool ammessi, mai chiedere nuova
  chat. Fail-open invariato.
- `instructions/fangbridge-core.md`: chat operator persistente
  multi-turno; cap/fresh solo wrapper headless Muse.
- Cap duro invariato dove serve: wrapper headless Muse 50k/fase,
  peak/ban gate, data-class/SECRET invariati.

Hook e policy sono letti a ogni invocazione: la correzione vale dal
prossimo messaggio anche nella TUI gia' aperta, senza riavvio.
Rollback: ripristinare cap 20000 e hook precedente da git.

## Alternative valutate

- Solo alzare cap lasciando STOP: rimanda il muro, non lo elimina.
- Togliere hook budget: perde alert/checkpoint/ledger, scartato.
- Nuova sessione con checkpoint handoff: resta opzione operator per
  cambio tema o contesto degradato, mai obbligo per budget.
- Compaction piu' aggressiva: gia' minimo supportato 10%; seam
  48/96/144k attivi. Sessioni critiche: checkpoint manuale 70-80k.

## Verifica

- Unit: test_fase77/82/94 aggiornati, 14 test OK; oltre soglia il
  testo contiene "stessa sessione/mai chiedere nuova chat", nessun
  "Budget STOP/session fresca".
- Multi-turno reale stessa sessione (Flash low, no-tools, sabato
  off-peak): messaggio 1 parola codice -> OK1 (miss 5.233, hit 896,
  output 143); resume stessa sessione, messaggio 2 richiama parola
  codice correttamente. Sessione sintetica rimossa dopo prova.
- Limite onesto: prova headless resume, non click TUI operator; hook
  message_submit e' lo stesso percorso TUI e la sua logica e'
  coperta dai test. Conferma finale: prossimo messaggio operator
  nella chat aperta deve proseguire senza richiesta nuova sessione.
