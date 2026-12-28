# 0005 — ADR leggeri da ora, storia non riscritta

- Stato: Accettato
- Data: 2026-12-22
- Origine: roadmap report 51 §2.6, Fase 40

## Contesto

DECISIONS.md, REGISTRO-SCARTI, COESIONE e MATRICE-COERENZA fanno
gia' gran parte del lavoro di registro. Gli ADR legacy di maggio
2026 (`docs/source/adr/`) sono incompleti: 0001 solo inline, 0002
file presente, 0003/0004 referenziati in toctree ma mai scritti.
Riscrivere la storia in ADR retroattivi costerebbe e falsificherebbe
le date.

## Decisione

Da Fase 40 ogni decisione nuova che vincola il futuro ha un ADR
numerato leggero in `docs/adr/NNNN-*.md` (template MADR minimo in
`template.md`), con indice in `README.md`. Numerazione in
continuita' con il legacy (da 0005). DECISIONS.md resta registro
storico/epistemico e punta qui. Un ADR accettato non si modifica
nella sostanza: si supersede con un nuovo ADR.

## Conseguenze

Continuita' per agenti e operator senza duplicare i registri
esistenti. Rischio: ADR scritti e mai riletti; mitigato da indice
unico e test di coerenza (numerazione unica, link indice validi,
campi stato/data presenti).

## Conferma / riapertura

Test Fase 40 verifica indice/file/stati. Riapertura: se un altro
registro diventa fonte unica delle decisioni, nuovo ADR.
