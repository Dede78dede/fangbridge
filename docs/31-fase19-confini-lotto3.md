# Fase 19 — Confini repo, registro scarti, classifica 99 server (2026-12-21)

## Test contratto completi
- Lotto 3 + restanti: **59/59 pass** in lotti sicuri, initialize+tools/list, env senza segreti, nessun tool chiamato.
- Totale sperimentali: **98/99 pass** (lotto1 19/20, lotto2 20/20, restanti 59/59). Fail unico: `chrome-devtools` timeout.
- Restano **0** da testare a contratto; restano test tool reali prima di promozione.

## Classifica completa
`docs/CLASSIFICA-99-SERVER.md` + `docs/classifica-99-server.csv`: per ognuno dei 99 categoria, contratto, tool, strategia utilizzo, interazione meta-router/CodeWhale agenti/sub proattiva, rischi, soluzioni.
Categorie: A coding/ops 32, B memoria 9, C web/dati 3, D privilegiato 16, E nicchia 18, F duplicato/non promuovere 20, G fail 1.
Strategia: meta-router propone per trigger, agente principale decide, subagenti A/B read-only, D solo approvazione+gate L1, promozione solo dopo test tool reali/latenza/audit/uso.

## Registro scarti
`docs/REGISTRO-SCARTI.md`: OpenFang, gateway duplicati/deprecated, demoni spenti, hands/metaorch/autonomy, skills in git, 21 server F/G con motivo/evidenza/riattivazione per revisione finale operator. D/E non sono scarti definitivi: opt-in con gate/misura.

## Confini repo
`docs/CONFINI-REPO.md`: models 1,1G e logs 149M già gitignored, restano su disco ai path attesi; data DB gitignored, playbook tracciati; rust-dbus-bridge target 456M/1369 file rimossi solo dall'indice git + gitignore, sorgenti tracciati, file intatti su disco. Nessuna cancellazione.
Verifica: Engram health ok su 7437, porte bridge 4203/4204 chiuse, target presente su disco, rust tracciati 3 file sorgente.
